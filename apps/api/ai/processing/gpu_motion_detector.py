from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from loguru import logger

from apps.api.app.torch_runtime import (
    bootstrap_cuda_environment,
    warmup_cuda_device,
)

# Bootstrap CUDA before importing torch
bootstrap_cuda_environment()

import torch


class GpuMotionDetector:
    """GPU-accelerated motion detection using PyTorch frame differencing.

    Instead of OpenCV's MOG2 (which is CPU-only), this computes the absolute
    difference between consecutive grayscale frames on the GPU.  Frame
    differencing is embarrassingly parallel and benefits greatly from
    thousands of CUDA cores.

    Falls back to CPU (NumPy) when CUDA is unavailable.
    """

    def __init__(self, threshold: float = 15.0, device: str | None = None) -> None:
        self.threshold = threshold
        self._prev_gray: torch.Tensor | None = None
        self._prev_gray_cpu: np.ndarray | None = None
        self._device = device
        self._using_cuda = False

        if torch.cuda.is_available():
            if device and device.startswith("cuda:"):
                self._device = device
            else:
                self._device = "cuda:0"
            self._using_cuda = True
            # Warm up the GPU
            warmup_cuda_device(torch, torch.device(self._device))
            logger.info("GpuMotionDetector using device: {}", self._device)
        else:
            self._device = "cpu"
            logger.info("GpuMotionDetector falling back to CPU (CUDA not available)")

    def process_frame(self, frame: np.ndarray) -> dict[str, Any]:
        """Process one BGR frame; return motion percentage and pixel count.

        Args:
            frame: BGR image from OpenCV (H, W, 3).

        Returns:
            dict with keys: 'percent' (float), 'pixels' (int).
        """
        # Convert to grayscale (on CPU – unavoidable for video I/O)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        if self._using_cuda:
            return self._process_gpu(gray)
        return self._process_cpu(gray)

    def _process_gpu(self, gray: np.ndarray) -> dict[str, Any]:
        """GPU-accelerated frame differencing."""
        # Upload grayscale frame to GPU
        curr = torch.from_numpy(gray).float().to(self._device)  # (H, W)

        if self._prev_gray is None:
            self._prev_gray = curr
            return {"percent": 0.0, "pixels": 0}

        # Absolute difference on GPU — the core parallel operation
        diff = torch.abs(curr - self._prev_gray)  # (H, W)
        self._prev_gray = curr

        # Threshold and count motion pixels on GPU
        motion_mask = diff > self.threshold  # (H, W) bool
        changed = int(motion_mask.sum().item())
        total = motion_mask.numel()

        return {"percent": (changed / total) * 100.0, "pixels": changed}

    def _process_cpu(self, gray: np.ndarray) -> dict[str, Any]:
        """CPU fallback using NumPy (identical algorithm)."""
        if self._prev_gray_cpu is None:
            self._prev_gray_cpu = gray
            return {"percent": 0.0, "pixels": 0}

        diff = np.abs(gray.astype(np.float32) - self._prev_gray_cpu.astype(np.float32))
        self._prev_gray_cpu = gray

        changed = int(np.sum(diff > self.threshold))
        total = diff.size

        return {"percent": (changed / total) * 100.0, "pixels": changed}

    def reset(self) -> None:
        """Clear the previous frame state (call when seeking to a new video)."""
        self._prev_gray = None
        self._prev_gray_cpu = None


def gpu_detect_motion(
    video_path: str,
    min_duration_sec: float = 2.0,
    merge_gap_sec: float = 5.0,
    pre_event_sec: float = 2.0,
    post_event_sec: float = 4.0,
    min_motion_percent: float = 0.05,
    min_segment_frames: int = 15,
    motion_threshold: float = 15.0,
    device: str | None = None,
) -> dict[str, Any]:
    """Run GPU-accelerated motion detection on a video file.

    Returns the same result dict as the CPU ``detect_motion_improved``
    function so it can be used as a drop-in replacement.
    """
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Cannot open: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    detector = GpuMotionDetector(threshold=motion_threshold, device=device)
    min_frames = max(min_segment_frames, int(min_duration_sec * fps))
    merge_gap = int(merge_gap_sec * fps)
    pre_buffer = int(pre_event_sec * fps)
    post_buffer = int(post_event_sec * fps)

    raw_motion: list[float] = []

    for frame_idx in range(total_frames):
        ret, frame = cap.read()
        if not ret:
            break

        result = detector.process_frame(frame)
        raw_motion.append(result["percent"])

        if frame_idx % 5000 == 0 and frame_idx != 0:
            logger.info("GPU motion: processed {}/{} frames", frame_idx, total_frames)

    cap.release()
    detector.reset()

    if not raw_motion:
        return {"segments": [], "total_frames": 0}

    raw_array = np.array(raw_motion)
    valid_motion = raw_array[raw_array >= min_motion_percent * 0.5]
    thresh = (
        max(float(np.percentile(valid_motion, 20)), min_motion_percent)
        if len(valid_motion) > 0
        else min_motion_percent
    )

    motion_frames = []
    for i, percent in enumerate(raw_motion):
        if percent >= thresh:
            motion_frames.append({
                "frame": i,
                "time": round(i / fps, 3),
                "percent": round(percent, 2),
            })

    if not motion_frames:
        return {"segments": [], "total_frames": total_frames, "fps": fps}

    segments = _build_segments(
        motion_frames, total_frames, fps, min_frames, merge_gap, pre_buffer, post_buffer
    )
    segments = _merge_segments(segments, merge_gap, total_frames, fps, pre_buffer, post_buffer)

    return {
        "video_name": Path(video_path).stem,
        "total_frames": total_frames,
        "fps": fps,
        "width": width,
        "height": height,
        "motion_frame_count": len(motion_frames),
        "segments": segments,
    }


def _build_segments(
    motion_frames: list[dict],
    total_frames: int,
    fps: float,
    min_frames: int,
    merge_gap: int,
    pre_buffer: int,
    post_buffer: int,
) -> list[dict]:
    """Group consecutive motion frames into candidate segments."""
    segments: list[dict] = []
    seg_start = motion_frames[0]["frame"]
    seg_end = motion_frames[0]["frame"]

    for i in range(1, len(motion_frames)):
        gap = motion_frames[i]["frame"] - motion_frames[i - 1]["frame"]
        if gap <= merge_gap:
            seg_end = motion_frames[i]["frame"]
        else:
            _append_segment(segments, seg_start, seg_end, total_frames, fps, min_frames, pre_buffer, post_buffer)
            seg_start = motion_frames[i]["frame"]
            seg_end = motion_frames[i]["frame"]

    _append_segment(segments, seg_start, seg_end, total_frames, fps, min_frames, pre_buffer, post_buffer)
    return segments


def _append_segment(
    segments: list[dict],
    start: int,
    end: int,
    total_frames: int,
    fps: float,
    min_frames: int,
    pre_buffer: int,
    post_buffer: int,
) -> None:
    """Append a segment if it meets the minimum frame requirement."""
    if end - start + 1 < min_frames:
        return

    start_exp = max(0, start - pre_buffer)
    end_exp = min(total_frames - 1, end + post_buffer)

    segments.append({
        "start_frame": start,
        "end_frame": end,
        "start_time": round(start / fps, 3),
        "end_time": round(end / fps, 3),
        "duration": round((end - start + 1) / fps, 2),
        "start_expanded": start_exp,
        "end_expanded": end_exp,
        "start_time_expanded": round(start_exp / fps, 3),
        "end_time_expanded": round(end_exp / fps, 3),
    })


def _merge_segments(
    segments: list[dict],
    merge_gap: int,
    total_frames: int,
    fps: float,
    pre_buffer: int,
    post_buffer: int,
) -> list[dict]:
    """Merge nearby segments that are within merge_gap of each other."""
    if not segments:
        return []

    merged = [segments[0].copy()]
    for seg in segments[1:]:
        gap = seg["start_frame"] - merged[-1]["end_frame"]
        if gap <= merge_gap:
            merged[-1]["end_frame"] = seg["end_frame"]
            merged[-1]["end_time"] = seg["end_time"]
            merged[-1]["duration"] = round(
                (merged[-1]["end_frame"] - merged[-1]["start_frame"] + 1) / fps, 2
            )
            merged[-1]["end_expanded"] = seg["end_expanded"]
            merged[-1]["end_time_expanded"] = seg["end_time_expanded"]
        else:
            merged.append(seg.copy())

    # Final filtering and envelope adjustment
    min_dur = int(2.0 * fps)
    final = [s for s in merged if (s["end_frame"] - s["start_frame"] + 1) >= min_dur]

    for seg in final:
        seg["start_expanded"] = max(0, seg["start_frame"] - pre_buffer)
        seg["end_expanded"] = min(total_frames - 1, seg["end_frame"] + post_buffer)
        seg["start_time_expanded"] = round(seg["start_expanded"] / fps, 3)
        seg["end_time_expanded"] = round(seg["end_expanded"] / fps, 3)

    return final


# ── Re-export extract_segments and helpers from the CPU module ──

from apps.api.ai.processing.motion_detector import (  # noqa: E402, F811
    extract_segments,
)
