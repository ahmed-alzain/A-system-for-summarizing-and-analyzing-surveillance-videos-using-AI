from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass
from math import hypot

import cv2
import numpy as np

from .config import AnalysisConfig

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class MotionFeatures:
    area: float = 0.0
    persistence: float = 0.0
    travel: float = 0.0
    coherence: float = 0.0
    direction: float = 0.0


@dataclass(slots=True)
class MotionResult:
    significant: bool
    candidate: bool
    score: float
    features: MotionFeatures
    boxes: list[tuple[int, int, int, int]]
    mask: np.ndarray
    raw_change_ratio: float
    reason: str = ""


class SignificantMotionDetector:
    """Detects meaningful scene motion without classifying objects.

    Repeated local motion is learned as a soft hotspot and down-weighted rather
    than permanently masked. Motion is scored using area, persistence, centroid
    travel, blob coherence and directional consistency.
    """

    def __init__(self, config: AnalysisConfig) -> None:
        self.cfg = config
        self.back_sub = cv2.createBackgroundSubtractorMOG2(
            history=config.background_history,
            varThreshold=config.var_threshold,
            detectShadows=config.detect_shadows,
        )
        self.activity_heat: np.ndarray | None = None
        self.frame_index = 0
        self.candidate_streak = 0
        self.missing_streak = 0
        self.centroids: deque[tuple[float, float]] = deque(maxlen=30)

        self.open_kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, (config.open_kernel, config.open_kernel)
        )
        self.close_kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, (config.close_kernel, config.close_kernel)
        )

    def process(self, frame: np.ndarray, warmup_frames: int = 0) -> MotionResult:
        self.frame_index += 1
        try:
            analysis_frame = self._resize(frame)
            gray = cv2.cvtColor(analysis_frame, cv2.COLOR_BGR2GRAY)
            gray = cv2.GaussianBlur(gray, (5, 5), 0)

            foreground = self.back_sub.apply(gray)
            # MOG2 shadows are normally value 127. Keep only confident foreground.
            _, foreground = cv2.threshold(foreground, 200, 255, cv2.THRESH_BINARY)
            foreground = cv2.morphologyEx(foreground, cv2.MORPH_OPEN, self.open_kernel)
            foreground = cv2.morphologyEx(foreground, cv2.MORPH_CLOSE, self.close_kernel)

            raw_change_ratio = float(np.count_nonzero(foreground)) / foreground.size
            self._update_heat(foreground)

            if self.frame_index <= warmup_frames:
                self._reset_track()
                return MotionResult(
                    significant=False,
                    candidate=False,
                    score=0.0,
                    features=MotionFeatures(),
                    boxes=[],
                    mask=foreground,
                    raw_change_ratio=raw_change_ratio,
                    reason="warmup",
                )

            if raw_change_ratio >= self.cfg.max_global_change_ratio:
                self._mark_missing()
                return MotionResult(
                    significant=False,
                    candidate=False,
                    score=0.0,
                    features=MotionFeatures(),
                    boxes=[],
                    mask=foreground,
                    raw_change_ratio=raw_change_ratio,
                    reason="global_change",
                )

            blobs = self._extract_blobs(foreground)
            total_weighted_area = sum(blob[4] for blob in blobs)
            largest_weighted_area = max((blob[4] for blob in blobs), default=0.0)
            frame_area = float(foreground.size)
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
            score = self.score_features(features)
            significant = (
                candidate
                and self.candidate_streak >= self.cfg.min_persistence_frames
                and score >= self.cfg.score_threshold
            )

            boxes = [(x, y, w, h) for x, y, w, h, _ in blobs]
            return MotionResult(
                significant=significant,
                candidate=candidate,
                score=score,
                features=features,
                boxes=boxes,
                mask=foreground,
                raw_change_ratio=raw_change_ratio,
                reason="significant" if significant else "below_threshold",
            )
        except Exception:
            LOGGER.exception(
                "[CPU detector] Error processing frame %d", self.frame_index,
            )
            # Return safe default — no motion detected
            return MotionResult(
                significant=False,
                candidate=False,
                score=0.0,
                features=MotionFeatures(),
                boxes=[],
                mask=np.zeros((1, self.cfg.width), dtype=np.uint8),
                raw_change_ratio=0.0,
                reason="error",
            )

    def score_features(self, features: MotionFeatures) -> float:
        w = self.cfg.weights
        score = (
            w.area * features.area
            + w.persistence * features.persistence
            + w.travel * features.travel
            + w.coherence * features.coherence
            + w.direction * features.direction
        )
        return float(np.clip(score, 0.0, 1.0))

    def _resize(self, frame: np.ndarray) -> np.ndarray:
        height, width = frame.shape[:2]
        if width == self.cfg.width:
            return frame
        ratio = self.cfg.width / width
        return cv2.resize(frame, (self.cfg.width, max(1, int(height * ratio))))

    def _update_heat(self, mask: np.ndarray) -> None:
        active = (mask > 0).astype(np.float32)
        if self.activity_heat is None or self.activity_heat.shape != active.shape:
            self.activity_heat = np.zeros_like(active)
        alpha = self.cfg.hotspot_learning_rate
        cv2.accumulateWeighted(active, self.activity_heat, alpha)

    def _extract_blobs(self, mask: np.ndarray) -> list[tuple[int, int, int, int, float]]:
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        if count <= 1:
            return []

        frame_area = mask.size
        minimum_raw_area = max(9, int(frame_area * self.cfg.min_blob_area_ratio * 0.25))
        heat = self.activity_heat
        blobs: list[tuple[int, int, int, int, float]] = []

        for label in range(1, count):
            x, y, w, h, raw_area = stats[label]
            if raw_area < minimum_raw_area:
                continue
            pixels = labels[y : y + h, x : x + w] == label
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
        area_span = max(
            1e-9, self.cfg.area_full_score_ratio - self.cfg.min_total_area_ratio
        )
        area_score = np.clip(
            (total_area_ratio - self.cfg.min_total_area_ratio) / area_span, 0.0, 1.0
        )
        persistence_score = np.clip(
            self.candidate_streak / max(1, self.cfg.persistence_full_score_frames), 0.0, 1.0
        )

        travel_score = 0.0
        direction_score = 0.0
        if len(self.centroids) >= 2:
            points = list(self.centroids)
            diagonal = hypot(self.cfg.width, self.cfg.width * 9 / 16)
            net = hypot(points[-1][0] - points[0][0], points[-1][1] - points[0][1])
            path = sum(
                hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:])
            )
            # Full travel score around 8% of the analysis-frame diagonal.
            travel_score = float(np.clip(net / max(1.0, diagonal * 0.08), 0.0, 1.0))
            direction_score = float(np.clip(net / max(path, 1e-6), 0.0, 1.0))

        total = sum(blob[4] for blob in blobs)
        largest = max((blob[4] for blob in blobs), default=0.0)
        coherence_score = float(np.clip(largest / max(total, 1e-6), 0.0, 1.0))

        return MotionFeatures(
            area=float(area_score),
            persistence=float(persistence_score),
            travel=travel_score,
            coherence=coherence_score,
            direction=direction_score,
        )

    def _mark_missing(self) -> None:
        self.missing_streak += 1
        if self.missing_streak > self.cfg.reset_after_missing_frames:
            self._reset_track()

    def _reset_track(self) -> None:
        self.candidate_streak = 0
        self.missing_streak = 0
        self.centroids.clear()
