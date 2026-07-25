from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Callable

from loguru import logger


class InferenceEngine:
    """Central inference engine that routes processing requests to the right handler.

    Supports multiple processing modes:
    - motion_detection: OpenCV-based motion detection (CPU, fast)
    - crowd_counting: YOLOX + ByteTrack (GPU required)
    - evaluation: Compare original vs summary quality
    """

    def __init__(self) -> None:
        self._handlers: dict[str, Callable] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        """Register built-in processing handlers."""
        self.register("motion_detection", self._motion_detection_handler)
        self.register("crowd_counting", self._crowd_counting_handler)
        self.register("evaluation", self._evaluation_handler)

    def register(self, name: str, handler: Callable) -> None:
        """Register a custom handler for a processing mode."""
        self._handlers[name] = handler
        logger.debug("Registered inference handler: {}", name)

    def run(
        self,
        mode: str,
        payload: dict[str, Any],
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """Run inference in the specified mode with the given payload.

        Args:
            mode: One of 'motion_detection', 'crowd_counting', 'evaluation'
            payload: Video path and configuration
            timeout: Optional timeout in seconds

        Returns:
            Processing results dictionary
        """
        handler = self._handlers.get(mode)
        if handler is None:
            raise ValueError(
                f"Unknown inference mode '{mode}'. "
                f"Available modes: {list(self._handlers.keys())}"
            )

        start = time.monotonic()
        logger.info("🧠 Running inference: mode={}", mode)

        try:
            result = handler(payload)
            elapsed = time.monotonic() - start
            result["inference_time_sec"] = round(elapsed, 3)
            logger.info("✅ Inference complete: mode={}, elapsed={:.2f}s", mode, elapsed)
            return result
        except Exception as exc:
            elapsed = time.monotonic() - start
            logger.exception(
                "❌ Inference failed: mode={}, elapsed={:.2f}s", mode, elapsed
            )
            raise

    # ── Built-in Handlers ──

    @staticmethod
    def _motion_detection_handler(payload: dict[str, Any]) -> dict[str, Any]:
        """Run motion detection on a video file using the SignificantMotionDetector."""
        from apps.api.features.ai.service import summarize_video

        video_path = payload.get("video_path", "")
        if not video_path or not Path(video_path).exists():
            raise FileNotFoundError(f"Video not found: {video_path}")

        config = payload.get("config", {})
        result = summarize_video(
            video_path=video_path,
            config=config,
            run_evaluation=False,
        )
        return {
            "segments": result.get("segments", []),
            "total_frames": result.get("total_frames", 0),
            "fps": result.get("fps"),
            "motion_frame_count": result.get("motion_frame_count", 0),
            "segment_count": result.get("segment_count", 0),
            "summary_video": result.get("summary_video"),
        }

    @staticmethod
    def _crowd_counting_handler(payload: dict[str, Any]) -> dict[str, Any]:
        """Run crowd counting on a video file."""
        from apps.api.ai.processing.crowd_counter import count_crowd_in_video

        video_path = payload.get("video_path", "")
        output_dir = payload.get("output_dir")
        config = payload.get("config", {})

        if not video_path or not Path(video_path).exists():
            raise FileNotFoundError(f"Video not found: {video_path}")

        return count_crowd_in_video(
            video_path=video_path,
            output_dir=output_dir or str(Path(video_path).parent),
            conf_threshold=config.get("conf_threshold", 0.3),
            nms_threshold=config.get("nms_threshold", 0.45),
            track_threshold=config.get("track_threshold", 0.5),
            track_buffer=config.get("track_buffer", 30),
            match_threshold=config.get("match_threshold", 0.8),
            min_box_area=config.get("min_box_area", 10.0),
        )

    @staticmethod
    def _evaluation_handler(payload: dict[str, Any]) -> dict[str, Any]:
        """Run summarization evaluation."""
        from apps.api.features.ai.service import evaluate_video

        return evaluate_video(
            original_path=payload.get("original_path", ""),
            summary_path=payload.get("summary_path", ""),
            output_path=payload.get("output_path"),
        )


# Module-level singleton
_engine: InferenceEngine | None = None


def get_engine() -> InferenceEngine:
    """Get or create the global inference engine singleton."""
    global _engine
    if _engine is None:
        _engine = InferenceEngine()
    return _engine


def run_inference(payload: dict[str, Any]) -> dict[str, Any]:
    """Simple entry point: run inference based on payload 'mode' field.

    Kept for backward compatibility with existing callers.
    """
    mode = payload.get("mode", "motion_detection")
    engine = get_engine()
    return engine.run(mode, payload)
