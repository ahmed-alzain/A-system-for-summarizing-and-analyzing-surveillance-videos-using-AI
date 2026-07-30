"""Live camera / RTSP streaming with real-time YOLOX crowd tracking overlay.

Provides a thread-safe OpenCV capture wrapper and an MJPEG generator that
yields JPEG frames with bounding-box overlays for web consumption.
"""

from __future__ import annotations

import queue
import threading
import time
from pathlib import Path

import cv2
import torch
from loguru import logger

from apps.api.app.torch_runtime import (
    cuda_autocast_context,
    inference_context,
    release_cuda_cache,
    resolve_torch_device_by_name,
    warmup_cuda_device,
)
from yolox.data.data_augment import preproc
from yolox.exp import get_exp
from yolox.tracker.byte_tracker import BYTETracker
from yolox.utils import postprocess
from yolox.utils.visualize import plot_tracking

from .detector import TrackerArgs


# ──────────────────────────────────────────────
# Threaded capture (decouples OpenCV read from processing)
# ──────────────────────────────────────────────


class ThreadedVideoCapture:
    """Threaded OpenCV VideoCapture to eliminate buffer latency in real-time streams.

    A background reader thread continuously captures frames into a single-slot
    queue so the main thread never blocks on ``cap.read()``.
    """

    def __init__(self, source: str | int) -> None:
        self.cap = cv2.VideoCapture(source)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # prevent backlog

        self.q: queue.Queue = queue.Queue(maxsize=1)
        self.stopped = False
        self.thread = threading.Thread(target=self._reader, daemon=True)
        self.thread.start()

    def _reader(self) -> None:
        consecutive_failures = 0
        while not self.stopped:
            try:
                ret, frame = self.cap.read()
            except cv2.error as exc:
                # RTSP streams often throw C++ exceptions on connection drop
                logger.warning("OpenCV read error (source may have disconnected): {}", exc)
                ret, frame = False, None
            except Exception as exc:
                logger.warning("Unexpected error in capture reader: {}", exc)
                ret, frame = False, None

            if not ret or frame is None:
                consecutive_failures += 1
                if consecutive_failures > 100:
                    logger.error("Threaded capture reader stopped: too many consecutive failures")
                    break
                time.sleep(0.1)
                continue

            consecutive_failures = 0
            # Discard stale frame if reader is faster than consumer
            if not self.q.empty():
                try:
                    self.q.get_nowait()
                except Exception:
                    pass
            try:
                self.q.put_nowait(frame)
            except Exception:
                pass
        self.cap.release()

    def read(self) -> tuple[bool, object]:
        if self.stopped:
            return False, None
        try:
            while not self.stopped:
                try:
                    return True, self.q.get(timeout=0.05)
                except queue.Empty:
                    continue
            return False, None
        except Exception:
            return False, None

    def isOpened(self) -> bool:
        return self.cap.isOpened()

    def get(self, prop: int) -> float:
        return self.cap.get(prop)

    def release(self) -> None:
        self.stopped = True
        try:
            self.cap.release()
        except Exception:
            pass


# ──────────────────────────────────────────────
# Global stream registry
# ──────────────────────────────────────────────

#: Holds references to active :class:`ThreadedVideoCapture` readers keyed by
#: source string so ``stop_live_crowd_count`` can shut them down.
active_live_streams: dict[str, ThreadedVideoCapture] = {}

#: Shared stop events per source — when set, ALL generators for that source
#: exit their loop immediately. This ensures stop kills every concurrent
#: generator (e.g. when the frontend re-opens the MJPEG connection).
stop_events: dict[str, threading.Event] = {}

#: Holds the latest crowd count per live source, updated by the streaming
#: generator so external API endpoints can query it.
live_counts: dict[str, dict] = {}


def stop_live_crowd_count(source: str) -> dict:
    """Explicitly release and shut down ALL active live streams for *source*."""
    # Signal every generator for this source to exit immediately
    evt = stop_events.get(source)
    if evt:
        evt.set()
    cap = active_live_streams.get(source)
    if cap:
        cap.release()
        active_live_streams.pop(source, None)
    live_counts.pop(source, None)
    stop_events.pop(source, None)
    logger.info(f"Explicitly released webcam/RTSP stream for source: {source}")
    if cap:
        return {"status": "stopped", "source": source}
    return {"status": "not_running", "source": source}


def get_live_count(source: str) -> dict:
    """Return the latest crowd count for a live stream source.

    Returns the count if the stream is active, or a zeroed response if not.
    """
    counts = live_counts.get(source)
    if counts is not None:
        return {"active": True, **counts}
    return {"active": False, "count": 0, "max_count": 0, "unique_count": 0}


# ──────────────────────────────────────────────
# MJPEG streaming generator
# ──────────────────────────────────────────────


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
    """Yield JPEG frames with crowd-tracking overlay for a live camera / RTSP stream.

    Each frame is a ``--frame`` multipart MJPEG chunk suitable for
    ``StreamingResponse`` in FastAPI.
    """
    # Parse source — number → webcam index, string → RTSP URL / file path
    # Note: FastAPI already decodes URL query parameters, so %40 stays as %40 (correct for RTSP)
    source_val: int | str = int(source) if source.isdigit() else source

    # ── Load YOLOX model ──
    exp = get_exp(exp_file, None)
    exp.test_conf = conf_threshold
    exp.nmsthre = nms_threshold
    exp.test_size = (320, 320)  # downscale for real-time speed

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

    # ── Tracker ──
    tracker_args = TrackerArgs(
        track_thresh=track_threshold,
        track_buffer=track_buffer,
        match_thresh=match_threshold,
        min_box_area=min_box_area,
    )

    cap = ThreadedVideoCapture(source_val)
    if not cap.isOpened():
        logger.error(f"Cannot open live source: {source}")
        return

    # Use a shared stop event so that calling stop_live_crowd_count
    # kills every concurrent generator for the same source.
    stop_evt = stop_events.setdefault(source, threading.Event())
    active_live_streams[source] = cap

    fps = float(cap.get(cv2.CAP_PROP_FPS)) or 30.0
    tracker = BYTETracker(tracker_args, frame_rate=fps)

    rgb_means = (0.485, 0.456, 0.406)
    std = (0.229, 0.224, 0.225)
    test_size = exp.test_size

    max_count = 0
    unique_tracks: set[int] = set()
    frame_idx = 0

    try:
        while True:
            if cap.stopped or stop_evt.is_set():
                break

            ret, frame = cap.read()
            if not ret or frame is None:
                break

            frame_idx += 1
            height, width = frame.shape[:2]

            # YOLOX inference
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
            online_ids: list[int] = []
            for t in online_targets:
                tlwh = t.tlwh
                tid = t.track_id
                vertical = tlwh[2] / tlwh[3] > tracker_args.aspect_ratio_thresh
                if tlwh[2] * tlwh[3] > tracker_args.min_box_area and not vertical:
                    online_tlwhs.append(tlwh)
                    online_ids.append(tid)
                    unique_tracks.add(tid)

            # Overlay
            online_im = plot_tracking(
                frame.copy(), online_tlwhs, online_ids, frame_id=frame_idx, fps=0.0
            )

            count = len(online_tlwhs)
            max_count = max(max_count, count)
            live_counts[source] = {
                "count": count,
                "max_count": max_count,
                "unique_count": len(unique_tracks),
            }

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
                lineType=cv2.LINE_AA,
            )
            cv2.putText(
                online_im,
                f"Max: {max_count} | Unique tracked: {len(unique_tracks)}",
                (25, 75),
                cv2.FONT_HERSHEY_DUPLEX,
                0.5,
                (255, 255, 255),
                1,
                lineType=cv2.LINE_AA,
            )

            # Encode as JPEG
            success, jpeg = cv2.imencode(".jpg", online_im)
            if not success:
                continue

            jpeg_bytes = jpeg.tobytes()
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + jpeg_bytes + b"\r\n"
            )

            # Minimal yield so the generator doesn't hog the CPU
            time.sleep(0.001)
    finally:
        cap.release()
        active_live_streams.pop(source, None)
        # Only clear the stop event if no new generator has taken over
        if stop_events.get(source) is stop_evt:
            stop_events.pop(source, None)
        release_cuda_cache(torch)
