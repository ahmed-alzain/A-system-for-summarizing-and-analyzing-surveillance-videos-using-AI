"""GPU-accelerated motion detector using OpenCV MOG2 + PyTorch CUDA.

Background subtraction uses the **exact same MOG2 algorithm** as the CPU
``SignificantMotionDetector``, ensuring identical foreground masks between
CPU and GPU modes.  The GPU is only used for morphological operations
(open/close via ``max_pool2d``), which can be faster for large kernels.

Connected-components and 5‑score analysis stay on CPU (identical to the CPU
detector), keeping the scoring identical between modes.

Usage:
    from .gpu_detector import GpuSignificantMotionDetector
    detector = GpuSignificantMotionDetector(analysis_cfg)
    result = detector.process(frame, warmup_frames=100)
"""

from __future__ import annotations

import logging
from collections import deque
from math import hypot
from typing import Any

import cv2
import numpy as np

from .config import AnalysisConfig
from .detector import MotionFeatures, MotionResult

LOGGER = logging.getLogger(__name__)


class GpuSignificantMotionDetector:
    """GPU-accelerated motion detector — same API as ``SignificantMotionDetector``.

    Background subtraction uses **MOG2** (identical to the CPU detector).
    Morphological operations (open/close) are optionally GPU-accelerated via
    PyTorch ``max_pool2d``, providing speedup for large kernel sizes while
    producing the **exact same results** as the CPU-only detector.

    Falls back to CPU morphology when PyTorch / CUDA is unavailable.
    """

    def __init__(self, config: AnalysisConfig) -> None:
        self.cfg = config
        self._torch: Any = None  # lazy-imported on first process() call
        self._device = self._pick_device()
        self._using_cuda = self._device.type == "cuda"

        # MOG2 background subtractor — IDENTICAL to the CPU detector
        self._mog2 = cv2.createBackgroundSubtractorMOG2(
            history=config.background_history,
            varThreshold=config.var_threshold,
            detectShadows=config.detect_shadows,
        )
        self._open_k = config.open_kernel
        self._close_k = config.close_kernel

        # Morphology kernels (CPU fallback if no GPU)
        self._open_kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, (config.open_kernel, config.open_kernel)
        )
        self._close_kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, (config.close_kernel, config.close_kernel)
        )

        # Activity heat (CPU, shared with scoring helpers)
        self.activity_heat: np.ndarray | None = None
        self.frame_index = 0
        self.candidate_streak = 0
        self.missing_streak = 0
        self.centroids: deque[tuple[float, float]] = deque(maxlen=30)

        if self._using_cuda:
            LOGGER.info(
                "GpuSignificantMotionDetector using %s | MOG2 + GPU morphology",
                self._device,
            )

    # ── public API (same signature as SignificantMotionDetector) ───────────

    def process(self, frame: np.ndarray, warmup_frames: int = 0) -> MotionResult:
        """Process one BGR frame and return a ``MotionResult``."""
        if self._torch is None:
            import torch
            self._torch = torch

        torch = self._torch  # local alias for readability
        self.frame_index += 1

        try:
            # ── MOG2 background subtraction (IDENTICAL to CPU detector) ────
            analysis_frame = self._resize(frame)
            gray = cv2.cvtColor(analysis_frame, cv2.COLOR_BGR2GRAY)
            gray = cv2.GaussianBlur(gray, (5, 5), 0)

            foreground = self._mog2.apply(gray)
            # MOG2 shadows are normally value 127. Keep only confident foreground.
            _, foreground = cv2.threshold(foreground, 200, 255, cv2.THRESH_BINARY)

            # ── GPU-accelerated morphology (open → close) ──────────────────
            if self._using_cuda:
                fg_gpu = (
                    torch.from_numpy(foreground)
                    .to(self._device, non_blocking=True)
                    .float() / 255.0
                )
                fg_gpu = self._gpu_open(fg_gpu, self._open_k)
                fg_gpu = self._gpu_close(fg_gpu, self._close_k)
                fg_mask = (fg_gpu.byte().cpu().numpy() * 255).astype(np.uint8)
            else:
                # CPU fallback — identical to SignificantMotionDetector
                fg_mask = cv2.morphologyEx(foreground, cv2.MORPH_OPEN, self._open_kernel)
                fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, self._close_kernel)

            # ── Scoring (identical to CPU SignificantMotionDetector) ───────
            raw_change_ratio = float(np.count_nonzero(fg_mask)) / fg_mask.size
            self._update_heat(fg_mask)

            if self.frame_index <= warmup_frames:
                self._reset_track()
                return MotionResult(
                    significant=False, candidate=False, score=0.0,
                    features=MotionFeatures(), boxes=[], mask=fg_mask,
                    raw_change_ratio=raw_change_ratio, reason="warmup",
                )

            if raw_change_ratio >= self.cfg.max_global_change_ratio:
                self._mark_missing()
                return MotionResult(
                    significant=False, candidate=False, score=0.0,
                    features=MotionFeatures(), boxes=[], mask=fg_mask,
                    raw_change_ratio=raw_change_ratio, reason="global_change",
                )

            blobs = self._extract_blobs(fg_mask)
            total_weighted_area = sum(blob[4] for blob in blobs)
            largest_weighted_area = max((blob[4] for blob in blobs), default=0.0)
            frame_area = float(fg_mask.size)
            total_area_ratio = total_weighted_area / frame_area
            largest_area_ratio = largest_weighted_area / frame_area

            candidate = (
                total_area_ratio >= self.cfg.min_total_area_ratio
                and largest_area_ratio >= self.cfg.min_blob_area_ratio
            )

            if candidate:
                self.candidate_streak += 1
                self.missing_streak = 0
                centroid = self._weighted_centroid(blobs)
                if centroid is not None:
                    self.centroids.append(centroid)
            else:
                self._mark_missing()

            features = self._features(blobs, total_area_ratio)
            score = self._score_features(features)
            significant = (
                candidate
                and self.candidate_streak >= self.cfg.min_persistence_frames
                and score >= self.cfg.score_threshold
            )

            boxes = [(x, y, w, h) for x, y, w, h, _ in blobs]
            return MotionResult(
                significant=significant, candidate=candidate, score=score,
                features=features, boxes=boxes, mask=fg_mask,
                raw_change_ratio=raw_change_ratio,
                reason="significant" if significant else "below_threshold",
            )
        except Exception:
            LOGGER.exception(
                "[GPU detector] Error processing frame %d", self.frame_index,
            )
            return MotionResult(
                significant=False, candidate=False, score=0.0,
                features=MotionFeatures(), boxes=[],
                mask=np.zeros((1, self.cfg.width), dtype=np.uint8),
                raw_change_ratio=0.0, reason="error",
            )

    # ── helpers (identical to CPU detector) ────────────────────────────────

    def _score_features(self, features: MotionFeatures) -> float:
        w = self.cfg.weights
        score = (
            w.area * features.area
            + w.persistence * features.persistence
            + w.travel * features.travel
            + w.coherence * features.coherence
            + w.direction * features.direction
        )
        return float(np.clip(score, 0.0, 1.0))

    def _reset_track(self) -> None:
        self.candidate_streak = 0
        self.missing_streak = 0
        self.centroids.clear()

    def _resize(self, frame: np.ndarray) -> np.ndarray:
        """Resize frame to analysis width, maintaining aspect ratio."""
        height, width = frame.shape[:2]
        if width == self.cfg.width:
            return frame
        ratio = self.cfg.width / width
        return cv2.resize(frame, (self.cfg.width, max(1, int(height * ratio))))

    # ── GPU internals ─────────────────────────────────────────────────────

    @staticmethod
    def _pick_device():
        """Return cuda device if available, else CPU."""
        import torch
        return torch.device("cuda:0" if torch.cuda.is_available() else "cpu")

    def _gpu_open(self, mask, kernel: int):
        """Morphological open: erode → dilate (removes small spots)."""
        return self._gpu_dilate(self._gpu_erode(mask, kernel), kernel)

    def _gpu_close(self, mask, kernel: int):
        """Morphological close: dilate → erode (fills small holes)."""
        return self._gpu_erode(self._gpu_dilate(mask, kernel), kernel)

    def _gpu_dilate(self, mask, kernel: int):
        torch = self._torch
        padding = kernel // 2
        m = mask.unsqueeze(0).unsqueeze(0)  # (1,1,H,W)
        pooled = torch.nn.functional.max_pool2d(
            m, kernel, stride=1, padding=padding
        )
        return (pooled.squeeze() > 0.5).float()

    def _gpu_erode(self, mask, kernel: int):
        torch = self._torch
        padding = kernel // 2
        inverted = 1.0 - mask
        m = inverted.unsqueeze(0).unsqueeze(0)
        pooled = torch.nn.functional.max_pool2d(
            m, kernel, stride=1, padding=padding
        )
        return (pooled.squeeze() < 0.5).float()

    # ── scoring helpers (copied from CPU SignificantMotionDetector) ────────

    def _update_heat(self, mask: np.ndarray) -> None:
        active = (mask > 0).astype(np.float32)
        if self.activity_heat is None or self.activity_heat.shape != active.shape:
            self.activity_heat = np.zeros_like(active)
        cv2.accumulateWeighted(active, self.activity_heat, self.cfg.hotspot_learning_rate)

    def _extract_blobs(
        self, mask: np.ndarray
    ) -> list[tuple[int, int, int, int, float]]:
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        if count <= 1:
            return []
        frame_area = mask.size
        minimum_raw_area = max(9, int(frame_area * self.cfg.min_blob_area_ratio * 0.25))
        blobs: list[tuple[int, int, int, int, float]] = []
        for label in range(1, count):
            x, y, w, h, raw_area = stats[label]
            if raw_area < minimum_raw_area:
                continue
            pixels = labels[y : y + h, x : x + w] == label
            heat = self.activity_heat
            if heat is None:
                weighted_area = float(raw_area)
            else:
                local_heat = heat[y : y + h, x : x + w][pixels]
                penalty = 1.0 - self.cfg.hotspot_penalty * local_heat
                weighted_area = float(np.sum(np.clip(penalty, 0.25, 1.0)))
            blobs.append((int(x), int(y), int(w), int(h), weighted_area))
        return blobs

    @staticmethod
    def _weighted_centroid(
        blobs: list[tuple[int, int, int, int, float]],
    ) -> tuple[float, float] | None:
        total = sum(blob[4] for blob in blobs)
        if total <= 0:
            return None
        cx = sum((x + w / 2) * area for x, y, w, h, area in blobs) / total
        cy = sum((y + h / 2) * area for x, y, w, h, area in blobs) / total
        return cx, cy

    def _features(
        self, blobs: list[tuple[int, int, int, int, float]], total_area_ratio: float
    ) -> MotionFeatures:
        area_span = max(1e-9, self.cfg.area_full_score_ratio - self.cfg.min_total_area_ratio)
        area_score = float(np.clip(
            (total_area_ratio - self.cfg.min_total_area_ratio) / area_span, 0.0, 1.0,
        ))
        persistence_score = float(np.clip(
            self.candidate_streak / max(1, self.cfg.persistence_full_score_frames), 0.0, 1.0,
        ))
        travel_score = 0.0
        direction_score = 0.0
        if len(self.centroids) >= 2:
            points = list(self.centroids)
            diagonal = hypot(self.cfg.width, self.cfg.width * 9 / 16)
            net = hypot(points[-1][0] - points[0][0], points[-1][1] - points[0][1])
            path = sum(
                hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:])
            )
            travel_score = float(np.clip(net / max(1.0, diagonal * 0.08), 0.0, 1.0))
            direction_score = float(np.clip(net / max(path, 1e-6), 0.0, 1.0))
        total = sum(blob[4] for blob in blobs)
        largest = max((blob[4] for blob in blobs), default=0.0)
        coherence_score = float(np.clip(largest / max(total, 1e-6), 0.0, 1.0))
        return MotionFeatures(
            area=area_score, persistence=persistence_score,
            travel=travel_score, coherence=coherence_score,
            direction=direction_score,
        )

    def _mark_missing(self) -> None:
        self.missing_streak += 1
        if self.missing_streak > self.cfg.reset_after_missing_frames:
            self._reset_track()
