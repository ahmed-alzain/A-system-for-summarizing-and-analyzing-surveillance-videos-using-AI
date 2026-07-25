"""Recorded-video crowd counting — YOLOX + BYTETracker analysis pipeline.

Orchestrates model loading, per-frame detection & tracking, overlay
rendering, statistics collection, and optional transcoding.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import cv2
import numpy as np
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
from .transcoder import transcode_for_web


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
    transcode_output: bool = False,
) -> dict:
    """Run person detection & tracking using YOLOX + BYTETracker on a video file.

    Overlays crowd counts, draws bounding boxes / track IDs, generates an
    annotated MP4, saves per-frame statistics to ``crowd_count.json``, and
    returns a summary dict with max / avg count and unique objects.
    """
    video_path_obj = Path(video_path)
    if not video_path_obj.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    output_dir_obj = Path(output_dir)
    output_dir_obj.mkdir(parents=True, exist_ok=True)

    output_video_path = output_dir_obj / "crowd_counting.mp4"
    output_json_path = output_dir_obj / "crowd_count.json"

    # ── 1. Load experiment config & model ──
    logger.info(f"Loading experiment config: {exp_file}")
    exp = get_exp(exp_file, None)
    exp.test_conf = conf_threshold
    exp.nmsthre = nms_threshold
    model = exp.get_model()

    # ── 2. Select device ──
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

    # ── 3. Load checkpoint weights ──
    logger.info(f"Loading weights from: {ckpt_path}")
    if not Path(ckpt_path).exists():
        raise FileNotFoundError(f"Checkpoint weights not found: {ckpt_path}")

    ckpt = torch.load(ckpt_path, map_location=dev)
    model.load_state_dict(ckpt["model"])

    # ── 4. Tracker ──
    tracker_args = TrackerArgs(
        track_thresh=track_threshold,
        track_buffer=track_buffer,
        match_thresh=match_threshold,
        min_box_area=min_box_area,
    )

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise ValueError(f"Cannot open video file: {video_path}")

    fps = float(cap.get(cv2.CAP_PROP_FPS)) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    tracker = BYTETracker(tracker_args, frame_rate=fps)

    # ── 5. Video writer ──
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(output_video_path), fourcc, fps, (width, height))

    # ── Pre-processing constants ──
    rgb_means = (0.485, 0.456, 0.406)
    std = (0.229, 0.224, 0.225)
    test_size = exp.test_size

    crowd_records: list[dict] = []
    max_count = 0
    total_count_sum = 0
    unique_tracks: set[int] = set()

    logger.info(
        f"Processing video: {video_path} ({total_frames} frames, "
        f"{width}x{height} @ {fps:.2f} FPS)"
    )

    frame_idx = 0
    t_start = time.time()

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame_idx += 1
        if frame_stride > 1 and frame_idx % frame_stride != 0:
            continue

        # YOLOX inference
        img, ratio = preproc(frame, test_size, rgb_means, std)
        img = torch.from_numpy(img).unsqueeze(0).float().to(dev)

        with inference_context(torch):
            with cuda_autocast_context(torch, using_cuda, enabled=use_mixed_precision):
                outputs = model(img)
                outputs = postprocess(outputs, exp.num_classes, exp.test_conf, exp.nmsthre)

        online_targets: list = []
        if outputs[0] is not None:
            online_targets = tracker.update(outputs[0], [height, width], test_size)

        online_tlwhs: list = []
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
        total_count_sum += count

        timestamp_sec = round(frame_idx / fps, 2)
        crowd_records.append({
            "frame_id": frame_idx,
            "timestamp": timestamp_sec,
            "count": count,
        })

        # Premium overlay design
        overlay = online_im.copy()
        cv2.rectangle(overlay, (10, 10), (320, 85), (20, 20, 20), -1)
        cv2.addWeighted(overlay, 0.4, online_im, 0.6, 0, online_im)
        cv2.putText(
            online_im,
            f"Crowd Count: {count}",
            (25, 45),
            cv2.FONT_HERSHEY_DUPLEX,
            0.8,
            (0, 240, 255),
            2,
            lineType=cv2.LINE_AA,
        )
        cv2.putText(
            online_im,
            f"Max Count: {max_count} | Unique: {len(unique_tracks)}",
            (25, 75),
            cv2.FONT_HERSHEY_DUPLEX,
            0.5,
            (255, 255, 255),
            1,
            lineType=cv2.LINE_AA,
        )

        writer.write(online_im)

        if frame_idx % 100 == 0:
            avg_fps_run = frame_idx / (time.time() - t_start)
            logger.info(
                f"Processed {frame_idx}/{total_frames} frames... ({avg_fps_run:.1f} FPS)"
            )

    cap.release()
    writer.release()

    avg_count = round(total_count_sum / max(1, frame_idx), 2)
    elapsed_time = time.time() - t_start

    stats_data = {
        "video_name": video_path_obj.stem,
        "total_frames": frame_idx,
        "max_count": max_count,
        "avg_count": avg_count,
        "unique_objects": len(unique_tracks),
        "processing_time_sec": round(elapsed_time, 2),
        "fps": round(fps, 2),
        "crowd_records": crowd_records,
    }

    with open(output_json_path, "w", encoding="utf-8") as f:
        json.dump(stats_data, f, indent=2)

    logger.info("Finished crowd counting processing.")
    if transcode_output:
        logger.info("Transcoding video for web playback...")
        transcode_for_web(str(output_video_path))

    release_cuda_cache(torch)
    return stats_data
