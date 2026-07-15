import os
import sys
import json
import time
import subprocess
from pathlib import Path

# Add apps/api to sys.path so yolox imports work
sys.path.append(str(Path(__file__).resolve().parents[2]))

import cv2
import numpy as np
from apps.api.app.torch_runtime import (
    cuda_autocast_context,
    inference_context,
    bootstrap_cuda_environment,
    release_cuda_cache,
    resolve_torch_device_by_name,
    warmup_cuda_device,
)

bootstrap_cuda_environment()

import torch
from loguru import logger

from yolox.data.data_augment import preproc
from yolox.exp import get_exp
from yolox.utils import postprocess
from yolox.utils.visualize import plot_tracking
from yolox.tracker.byte_tracker import BYTETracker

class TrackerArgs:
    def __init__(
        self,
        track_thresh=0.5,
        track_buffer=30,
        match_thresh=0.8,
        aspect_ratio_thresh=1.6,
        min_box_area=10,
        mot20=False
    ):
        self.track_thresh = track_thresh
        self.track_buffer = track_buffer
        self.match_thresh = match_thresh
        self.aspect_ratio_thresh = aspect_ratio_thresh
        self.min_box_area = min_box_area
        self.mot20 = mot20


def _transcode_for_web(output_path: str) -> None:
    """Convert the generated video into a browser-friendly H.264 MP4 when possible."""
    try:
        import imageio_ffmpeg
    except ImportError:
        logger.warning("imageio-ffmpeg not installed, skipping transcoding")
        return

    source = Path(output_path)
    if not source.exists():
        return

    ffmpeg_executable = imageio_ffmpeg.get_ffmpeg_exe()
    temporary_output = source.with_name(f"{source.stem}.websafe{source.suffix}")

    command = [
        ffmpeg_executable,
        "-y",
        "-i",
        str(source),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(temporary_output),
    ]

    try:
        completed = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            text=True,
        )
        if completed.returncode != 0 or not temporary_output.exists():
            logger.error(f"FFmpeg transcoding failed: {completed.stderr}")
            temporary_output.unlink(missing_ok=True)
            return

        temporary_output.replace(source)
        logger.info(f"Successfully transcoded {source} for web playback")
    except OSError as e:
        logger.error(f"FFmpeg process error: {e}")
        temporary_output.unlink(missing_ok=True)


def count_crowd_in_video(
    video_path: str,
    output_dir: str,
    exp_file: str = "apps/api/exps/example/mot/yolox_m_mix_det.py",
    ckpt_path: str = "pretrained/bytetrack_m_mot17.pth.tar",
    conf_threshold: float = 0.3,
    nms_threshold: float = 0.45,
    track_threshold: float = 0.5,
    track_buffer: int = 30,
    match_threshold: float = 0.8,
    min_box_area: float = 10,
    device: str = "cuda:0",
    target_gpu_name: str = "NVIDIA GeForce RTX 2050",
    cuda_memory_fraction: float | None = None,
    use_mixed_precision: bool = True,
    frame_stride: int = 1,
    test_size_override: tuple[int, int] | None = None,
    transcode_output: bool = False
) -> dict:
    """Runs person detection & tracking using YOLOX + BYTETracker on a video,

    overlays the crowd counts and paths, generates an annotated video, and
    saves stats.
    """
    video_path_obj = Path(video_path)
    if not video_path_obj.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    # Set up directories
    output_dir_obj = Path(output_dir)
    output_dir_obj.mkdir(parents=True, exist_ok=True)

    output_video_path = output_dir_obj / "crowd_counting.mp4"
    output_json_path = output_dir_obj / "crowd_count.json"

    # 1. Load Experiment Config & Model
    logger.info(f"Loading experiment config: {exp_file}")
    exp = get_exp(exp_file, None)
    
    # Apply custom overrides
    exp.test_conf = conf_threshold
    exp.nmsthre = nms_threshold
    
    model = exp.get_model()
    
    # 2. Select Device
    dev, using_cuda = resolve_torch_device_by_name(
        torch,
        target_device_name=target_gpu_name,
        cuda_memory_fraction=cuda_memory_fraction,
    )
    if using_cuda:
        gpu_name = torch.cuda.get_device_name(dev.index or 0)
        logger.info("Using {} for YOLOX inference ({})", dev, gpu_name)
    else:
        logger.info("Using {} for YOLOX inference", dev)

    model.to(dev)
    model.eval()
    warmup_cuda_device(torch, dev)

    # 3. Load Checkpoint Weights
    logger.info(f"Loading weights from: {ckpt_path}")
    if not Path(ckpt_path).exists():
        raise FileNotFoundError(f"Checkpoint weights not found: {ckpt_path}")
    
    ckpt = torch.load(ckpt_path, map_location=dev)
    model.load_state_dict(ckpt["model"])

    # 4. Initialize Tracker & Args
    tracker_args = TrackerArgs(
        track_thresh=track_threshold,
        track_buffer=track_buffer,
        match_thresh=match_threshold,
        min_box_area=min_box_area
    )
    
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise ValueError(f"Cannot open video file: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    tracker = BYTETracker(tracker_args, frame_rate=fps)

    # 5. Initialize Video Writer
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(output_video_path), fourcc, fps, (width, height))

    # Pre-processing constants
    rgb_means = (0.485, 0.456, 0.406)
    std = (0.229, 0.224, 0.225)
    test_size = exp.test_size

    crowd_records = []
    max_count = 0
    total_count_sum = 0
    unique_tracks = set()

    logger.info(f"Processing video: {video_path} ({total_frames} frames, {width}x{height} @ {fps:.2f} FPS)")
    
    frame_idx = 0
    t_start = time.time()
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
            
        frame_idx += 1

        if frame_stride > 1 and frame_idx % frame_stride != 0:
            continue
        
        # Preprocessing for YOLOX
        img, ratio = preproc(frame, test_size, rgb_means, std)
        img = torch.from_numpy(img).unsqueeze(0).float().to(dev)
        
        with inference_context(torch):
            with cuda_autocast_context(torch, using_cuda, enabled=use_mixed_precision):
                outputs = model(img)
                outputs = postprocess(outputs, exp.num_classes, exp.test_conf, exp.nmsthre)
            
        online_targets = []
        if outputs[0] is not None:
            online_targets = tracker.update(outputs[0], [height, width], test_size)
            
        online_tlwhs = []
        online_ids = []
        online_scores = []
        
        for t in online_targets:
            tlwh = t.tlwh
            tid = t.track_id
            vertical = tlwh[2] / tlwh[3] > tracker_args.aspect_ratio_thresh
            if tlwh[2] * tlwh[3] > tracker_args.min_box_area and not vertical:
                online_tlwhs.append(tlwh)
                online_ids.append(tid)
                online_scores.append(t.score)
                unique_tracks.add(tid)
                
        # Draw tracking bounding boxes
        online_im = plot_tracking(
            frame.copy(), online_tlwhs, online_ids, frame_id=frame_idx, fps=0.0
        )
        
        # Draw the crowd count overlay in Arabic & English style
        count = len(online_tlwhs)
        max_count = max(max_count, count)
        total_count_sum += count
        
        timestamp_sec = round(frame_idx / fps, 2)
        crowd_records.append({
            "frame_id": frame_idx,
            "timestamp": timestamp_sec,
            "count": count
        })
        
        # Premium Overlay Design
        # Draw beautiful translucent backdrop
        overlay = online_im.copy()
        cv2.rectangle(overlay, (10, 10), (320, 85), (20, 20, 20), -1)
        cv2.addWeighted(overlay, 0.4, online_im, 0.6, 0, online_im)
        
        # Overlay text details
        cv2.putText(
            online_im,
            f"Crowd Count: {count}",
            (25, 45),
            cv2.FONT_HERSHEY_DUPLEX,
            0.8,
            (0, 240, 255),
            2,
            lineType=cv2.LINE_AA
        )
        cv2.putText(
            online_im,
            f"Max Count: {max_count} | Unique: {len(unique_tracks)}",
            (25, 75),
            cv2.FONT_HERSHEY_DUPLEX,
            0.5,
            (255, 255, 255),
            1,
            lineType=cv2.LINE_AA
        )

        writer.write(online_im)
        
        if frame_idx % 100 == 0:
            avg_fps_run = frame_idx / (time.time() - t_start)
            logger.info(f"Processed {frame_idx}/{total_frames} frames... ({avg_fps_run:.1f} FPS)")

    cap.release()
    writer.release()
    
    avg_count = round(total_count_sum / max(1, frame_idx), 2)
    elapsed_time = time.time() - t_start
    
    # Save the statistical results
    stats_data = {
        "video_name": video_path_obj.stem,
        "total_frames": frame_idx,
        "max_count": max_count,
        "avg_count": avg_count,
        "unique_objects": len(unique_tracks),
        "processing_time_sec": round(elapsed_time, 2),
        "fps": round(fps, 2),
        "crowd_records": crowd_records
    }
    
    with open(output_json_path, "w", encoding="utf-8") as f:
        json.dump(stats_data, f, indent=2)
        
    logger.info("Finished crowd counting processing.")
    if transcode_output:
        logger.info("Transcoding video for web playback...")
        _transcode_for_web(str(output_video_path))
    release_cuda_cache(torch)

    return stats_data


class ThreadedVideoCapture:
    """Threaded OpenCV VideoCapture to eliminate buffer latency in real-time streams."""
    def __init__(self, source):
        self.cap = cv2.VideoCapture(source)
        # Set minimal buffer size in OpenCV to prevent backlog
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        import queue
        self.q = queue.Queue(maxsize=1)
        self.stopped = False
        import threading
        self.thread = threading.Thread(target=self._reader, daemon=True)
        self.thread.start()

    def _reader(self):
        import time
        consecutive_failures = 0
        while not self.stopped:
            ret, frame = self.cap.read()
            if not ret or frame is None:
                consecutive_failures += 1
                if consecutive_failures > 100:
                    logger.error("Threaded capture reader stopped: too many consecutive failures")
                    break
                time.sleep(0.05)
                continue
            
            consecutive_failures = 0
            # Discard old frame if it exists in the queue
            if not self.q.empty():
                try:
                    self.q.get_nowait()
                except Exception:
                    pass
            # Use non-blocking put to prevent reader thread from ever blocking
            try:
                self.q.put_nowait(frame)
            except Exception:
                pass
        self.cap.release()

    def read(self):
        if self.stopped:
            return False, None
        import queue
        try:
            # Poll the queue with a very small timeout (0.05s) to detect self.stopped instantly
            while not self.stopped:
                try:
                    return True, self.q.get(timeout=0.05)
                except queue.Empty:
                    continue
            return False, None
        except Exception:
            return False, None

    def isOpened(self):
        return self.cap.isOpened()

    def get(self, prop):
        return self.cap.get(prop)

    def release(self):
        self.stopped = True
        # Force release OpenCV capture immediately to turn off laptop webcam light instantly
        try:
            self.cap.release()
        except Exception:
            pass


# Global registry to hold references to active live stream readers
active_live_streams = {}


def stop_live_crowd_count(source: str) -> dict:
    """Explicitly releases and shuts down the active live camera stream by source."""
    cap = active_live_streams.get(source)
    if cap:
        cap.release()
        active_live_streams.pop(source, None)
        logger.info(f"Explicitly released webcam/RTSP stream for source: {source}")
        return {"status": "stopped", "source": source}
    return {"status": "not_running", "source": source}


def stream_live_crowd_count(
    source: str,
    exp_file: str = "apps/api/exps/example/mot/yolox_m_mix_det.py",
    ckpt_path: str = "pretrained/bytetrack_m_mot17.pth.tar",
    conf_threshold: float = 0.3,
    nms_threshold: float = 0.45,
    track_threshold: float = 0.5,
    track_buffer: int = 30,
    match_threshold: float = 0.8,
    min_box_area: float = 10,
    device: str = "cuda:0",
    target_gpu_name: str = "NVIDIA GeForce RTX 2050",
    cuda_memory_fraction: float | None = None,
    use_mixed_precision: bool = True,
):
    """Generates JPEG frame stream with crowd tracking overlay for live camera (webcam/RTSP) without lag."""
    # Parse source
    if source.isdigit():
        source_val = int(source)
    else:
        source_val = source

    exp = get_exp(exp_file, None)
    exp.test_conf = conf_threshold
    exp.nmsthre = nms_threshold
    exp.test_size = (320, 320)  # Downscale further to 320x320 for extremely fast real-time CPU speedup!
    
    model = exp.get_model()
    
    dev, using_cuda = resolve_torch_device_by_name(
        torch,
        target_device_name=target_gpu_name,
        cuda_memory_fraction=cuda_memory_fraction,
    )
    if using_cuda:
        gpu_name = torch.cuda.get_device_name(dev.index or 0)
        logger.info("Using {} for live YOLOX inference ({})", dev, gpu_name)
    else:
        logger.info("Using {} for live YOLOX inference", dev)

    model.to(dev)
    model.eval()
    warmup_cuda_device(torch, dev)

    if ckpt_path and Path(ckpt_path).exists():
        ckpt = torch.load(ckpt_path, map_location=dev)
        model.load_state_dict(ckpt["model"])

    tracker_args = TrackerArgs(
        track_thresh=track_threshold,
        track_buffer=track_buffer,
        match_thresh=match_threshold,
        min_box_area=min_box_area
    )
    
    cap = ThreadedVideoCapture(source_val)
    if not cap.isOpened():
        logger.error(f"Cannot open live source: {source}")
        return

    # Register the active capture stream
    active_live_streams[source] = cap

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    tracker = BYTETracker(tracker_args, frame_rate=fps)

    rgb_means = (0.485, 0.456, 0.406)
    std = (0.229, 0.224, 0.225)
    test_size = exp.test_size

    max_count = 0
    unique_tracks = set()
    frame_idx = 0

    try:
        while True:
            # If stream has been marked as stopped externally, break immediately
            if cap.stopped:
                break

            ret, frame = cap.read()
            if not ret or frame is None:
                break
                
            frame_idx += 1
            height, width = frame.shape[:2]
            
            # Preprocessing for YOLOX
            img, ratio = preproc(frame, test_size, rgb_means, std)
            img = torch.from_numpy(img).unsqueeze(0).float().to(dev)
            
            with inference_context(torch):
                with cuda_autocast_context(torch, using_cuda, enabled=use_mixed_precision):
                    outputs = model(img)
                    outputs = postprocess(outputs, exp.num_classes, exp.test_conf, exp.nmsthre)
                
            online_targets = []
            if outputs[0] is not None:
                online_targets = tracker.update(outputs[0], [height, width], test_size)
                
            online_tlwhs = []
            online_ids = []
            online_scores = []
            
            for t in online_targets:
                tlwh = t.tlwh
                tid = t.track_id
                vertical = tlwh[2] / tlwh[3] > tracker_args.aspect_ratio_thresh
                if tlwh[2] * tlwh[3] > tracker_args.min_box_area and not vertical:
                    online_tlwhs.append(tlwh)
                    online_ids.append(tid)
                    online_scores.append(t.score)
                    unique_tracks.add(tid)
                    
            # Draw tracking bounding boxes
            online_im = plot_tracking(
                frame.copy(), online_tlwhs, online_ids, frame_id=frame_idx, fps=0.0
            )
            
            count = len(online_tlwhs)
            max_count = max(max_count, count)
            
            # Premium Overlay Design
            overlay = online_im.copy()
            cv2.rectangle(overlay, (10, 10), (360, 85), (20, 20, 20), -1)
            cv2.addWeighted(overlay, 0.4, online_im, 0.6, 0, online_im)
            
            cv2.putText(
                online_im,
                f"LIVE Crowd Count: {count}",
                (25, 45),
                cv2.FONT_HERSHEY_DUPLEX,
                0.8,
                (0, 240, 255),
                2,
                lineType=cv2.LINE_AA
            )
            cv2.putText(
                online_im,
                f"Max: {max_count} | Unique tracked: {len(unique_tracks)}",
                (25, 75),
                cv2.FONT_HERSHEY_DUPLEX,
                0.5,
                (255, 255, 255),
                1,
                lineType=cv2.LINE_AA
            )

            # Encode as JPEG
            ret, jpeg = cv2.imencode('.jpg', online_im)
            if not ret:
                continue
            
            jpeg_bytes = jpeg.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + jpeg_bytes + b'\r\n')
            
            # Minimal sleep just to yield CPU control without introducing lag
            time.sleep(0.001)
    finally:
        cap.release()
        active_live_streams.pop(source, None)
        release_cuda_cache(torch)
