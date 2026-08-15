from __future__ import annotations

import glob
import json
import logging
import re
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from fastapi import HTTPException
from loguru import logger

from apps.api.ai.processing.motion_summary import (
    AnalysisConfig,
    EventRecorder,
    GpuSignificantMotionDetector,
    RecordingConfig,
    ScoreWeights,
    SignificantMotionDetector,
    build_summary,
)

from apps.api.app.config import (
    RESULTS_DIR,
    UPLOADS_DIR,
    VIDEO_EXTENSIONS,
    MAX_UPLOAD_SIZE_BYTES,
)

from apps.api.ai.processing.crowd_counter import count_crowd_in_video

import cv2
import numpy as np

LOGGER = logging.getLogger(__name__)

# Try to resolve ffmpeg path for build_summary, fall back to imageio
_FFMPEG_PATH: str = "ffmpeg"
try:
    import imageio_ffmpeg
    _FFMPEG_PATH = imageio_ffmpeg.get_ffmpeg_exe()
except ImportError:
    pass


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-").lower()
    return cleaned or "video"


def _result_urls(video_name: str, source_suffix: str) -> tuple[str, str]:
    summary_url = f"/results/{video_name}/summary.mp4"
    source_url = f"/uploads/{video_name}{source_suffix}"
    return summary_url, source_url


def find_videos(directory: str | Path) -> list[str]:
    directory = str(directory)
    videos: list[str] = []
    for ext in VIDEO_EXTENSIONS:
        pattern = str(Path(directory) / f"*{ext}")
        videos.extend(glob.glob(pattern))
    return sorted(set(videos))


def summarize_video(
    video_path: str | Path,
    output_dir: str | Path | None = None,
    config: dict | None = None,
    run_evaluation: bool = True,
    progress_callback: Callable[[int, str], None] | None = None,
) -> dict:
    """Summarize a video using the significant-motion pipeline.

    Uses VideoPipeline's approach: detect motion → record event clips →
    concatenate into summary.mp4 via ``build_summary``.
    """
    try:
        video_path = Path(video_path)
        video_name = video_path.stem

        if output_dir is None:
            output_dir = RESULTS_DIR / video_name
        else:
            output_dir = Path(output_dir)

        output_dir.mkdir(parents=True, exist_ok=True)
        events_dir = output_dir / "events"

        # Clean up previous event clips and metadata from past runs to prevent clip accumulation
        if events_dir.exists():
            import shutil
            try:
                shutil.rmtree(events_dir)
            except Exception:
                LOGGER.warning("Could not completely clear events directory: %s", events_dir)
        events_dir.mkdir(parents=True, exist_ok=True)

        for old_filename in ("events.jsonl", "timeline.json", "evaluation.json", "summary.mp4"):
            old_path = output_dir / old_filename
            if old_path.exists():
                try:
                    old_path.unlink(missing_ok=True)
                except Exception:
                    LOGGER.warning("Could not delete old file %s", old_path)

        cfg = config or {}
        weights_raw = cfg.get("weights", {})
        if isinstance(weights_raw, dict):
            weights = ScoreWeights(
                area=weights_raw.get("area", 0.30),
                persistence=weights_raw.get("persistence", 0.20),
                travel=weights_raw.get("travel", 0.20),
                coherence=weights_raw.get("coherence", 0.15),
                direction=weights_raw.get("direction", 0.15),
            ).normalized()
        else:
            weights = ScoreWeights().normalized()

        # ── Build analysis config ─────────────────────────────────────────────
        analysis_cfg = AnalysisConfig(
            width=cfg.get("width", 640),
            fps=cfg.get("analysis_fps", 8.0),
            warmup_seconds=cfg.get("warmup_seconds", 15.0),
            background_history=cfg.get("background_history", 500),
            var_threshold=cfg.get("var_threshold", 20.0),
            detect_shadows=cfg.get("detect_shadows", True),
            min_blob_area_ratio=cfg.get("min_blob_area_ratio", 0.0015),
            min_total_area_ratio=cfg.get("min_total_area_ratio", 0.0025),
            area_full_score_ratio=cfg.get("area_full_score_ratio", 0.030),
            max_global_change_ratio=cfg.get("max_global_change_ratio", 0.65),
            min_persistence_frames=cfg.get("min_persistence_frames", 3),
            persistence_full_score_frames=cfg.get("persistence_full_score_frames", 8),
            reset_after_missing_frames=cfg.get("reset_after_missing_frames", 2),
            hotspot_learning_rate=cfg.get("hotspot_learning_rate", 0.003),
            hotspot_penalty=cfg.get("hotspot_penalty", 0.65),
            open_kernel=cfg.get("open_kernel", 3),
            close_kernel=cfg.get("close_kernel", 9),
            score_threshold=cfg.get("score_threshold", 0.52),
            weights=weights,
        )

        recording_cfg = RecordingConfig(
            pre_seconds=cfg.get("pre_seconds", 2.0),
            post_seconds=cfg.get("post_seconds", 4.0),
            min_event_seconds=cfg.get("min_event_seconds", 1.0),
            max_event_seconds=cfg.get("max_event_seconds", 180.0),
            jpeg_quality=cfg.get("jpeg_quality", 85),
            codec=cfg.get("codec", "mp4v"),
            default_fps=cfg.get("default_fps", 15.0),
        )

        # Initialize variables before try block so they survive exceptions
        summary_path = output_dir / "summary.mp4"
        timeline: list[dict] = []
        source_fps = 30.0
        total_frames = 0
        width = 0
        height = 0

        if progress_callback:
            progress_callback(5, "Opening video file")

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise ValueError(f"Cannot open video: {video_path}")

        try:
            source_fps = float(cap.get(cv2.CAP_PROP_FPS))
            if not np.isfinite(source_fps) or source_fps < 1:
                source_fps = recording_cfg.default_fps

            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            frame_size = (width, height)

            if progress_callback:
                progress_callback(10, "Setting up motion detector")

            use_gpu = cfg.get("use_gpu", False)
            if use_gpu:
                try:
                    import torch
                    if torch.cuda.is_available():
                        detector = GpuSignificantMotionDetector(analysis_cfg)
                        LOGGER.info("Using GPU-accelerated motion detector")
                    else:
                        LOGGER.warning("GPU requested but CUDA unavailable; falling back to CPU")
                        detector = SignificantMotionDetector(analysis_cfg)
                except ImportError:
                    LOGGER.warning("GPU requested but torch not installed; falling back to CPU")
                    detector = SignificantMotionDetector(analysis_cfg)
            else:
                detector = SignificantMotionDetector(analysis_cfg)
            recorder = EventRecorder(output_dir, frame_size, source_fps, recording_cfg)

            analysis_every = max(1, round(source_fps / analysis_cfg.fps))
            warmup_frames = round(
                analysis_cfg.warmup_seconds * source_fps / analysis_every
            )
            report_interval = max(1, total_frames // 20)

            frame_index = 0
            motion_frame_count = 0

            if progress_callback:
                progress_callback(15, "Analysing frames for motion")

            # ── Process every frame ──
            for _ in range(total_frames):
                try:
                    ret, frame = cap.read()
                    if not ret:
                        break

                    frame_index += 1
                    stream_seconds = frame_index / source_fps
                    score_for_recorder: float | None = None

                    if frame_index % analysis_every == 0:
                        result = detector.process(frame, warmup_frames=warmup_frames)
                        if result.significant:
                            score_for_recorder = result.score
                            motion_frame_count += 1

                    recorder.add_frame(frame, stream_seconds, score_for_recorder)

                    # Progress
                    if progress_callback and frame_index % report_interval == 0:
                        pct = 15 + int((frame_index / max(total_frames, 1)) * 60)
                        progress_callback(
                            pct,
                            f"Analysing frame {frame_index}/{total_frames}",
                        )
                except Exception:
                    LOGGER.exception(
                        "Error processing frame %d/%d (video: %s)",
                        frame_index, total_frames, video_name,
                    )
                    # Continue with next frame instead of crashing
                    continue

            if progress_callback:
                progress_callback(80, "Finishing event recording")

            # ── Close recorder (flushes pending events) ──
            try:
                event_paths = recorder.close()
            except Exception:
                LOGGER.exception("Failed to close event recorder for %s", video_name)
                event_paths = []

            # ── Build summary video ──
            if progress_callback:
                progress_callback(85, "Building summary video")

            if event_paths:
                try:
                    build_summary(events_dir, summary_path, ffmpeg=_FFMPEG_PATH)
                except RuntimeError as exc:
                    LOGGER.exception(
                        "build_summary failed for %s — summary video may be empty", video_name,
                    )
            else:
                LOGGER.info("No motion events detected; no summary file created.")

            if progress_callback:
                progress_callback(95, "Writing timeline")

            # ── Build timeline from event metadata ──
            metadata_file = output_dir / "events.jsonl"
            if metadata_file.exists():
                with metadata_file.open("r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            evt = json.loads(line)
                            timeline.append({
                                "start_time": round(evt.get("stream_start_seconds", 0), 3),
                                "end_time": round(evt.get("stream_end_seconds", 0), 3),
                                "duration": round(evt.get("duration_seconds", 0), 2),
                                "peak_score": round(evt.get("peak_motion_score", 0), 4),
                            })
                        except json.JSONDecodeError:
                            LOGGER.exception("Failed to parse timeline line: %s", line[:200])
                            continue

        finally:
            cap.release()

        # ── Save timeline ──
        timeline_file = output_dir / "timeline.json"
        try:
            with timeline_file.open("w", encoding="utf-8") as f:
                json.dump(timeline, f, indent=2)
        except Exception:
            LOGGER.exception("Failed to save timeline file for %s", video_name)

        # ── Evaluation ──
        evaluation_file = output_dir / "evaluation.json"
        evaluation_report = None
        if run_evaluation and summary_path.exists() and summary_path.stat().st_size > 0:
            evaluation_report = _evaluate_summarization(
                str(video_path), str(summary_path), str(evaluation_file)
            )

        suffix = video_path.suffix or ".mp4"
        summary_video_url, source_video_url = _result_urls(video_name, suffix)

        if progress_callback:
            progress_callback(100, "Done")

        return {
            "video_name": video_name,
            "total_frames": total_frames,
            "fps": source_fps,
            "width": width,
            "height": height,
            "motion_frame_count": motion_frame_count,
            "segment_count": len(timeline),
            "output_dir": str(output_dir),
            "summary_video": str(summary_path) if summary_path.exists() and summary_path.stat().st_size > 0 else None,
            "summary_video_url": summary_video_url if (summary_path.exists() and summary_path.stat().st_size > 0) else None,
            "source_video_url": source_video_url if (UPLOADS_DIR / f"{video_name}{suffix}").exists() else None,
            "timeline_file": str(timeline_file),
            "evaluation_file": str(evaluation_file) if evaluation_report else None,
            "segments": timeline,
            "timeline": timeline,
        }

    except Exception:
        LOGGER.exception("summarize_video failed for %s", str(video_path))
        raise


def _evaluate_summarization(
    original_path: str, summary_path: str, output_path: str | None = None
) -> dict | None:
    """Simple evaluation: compare original vs summary duration."""
    try:
        orig = cv2.VideoCapture(original_path)
        summ = cv2.VideoCapture(summary_path)

        orig_frames = int(orig.get(cv2.CAP_PROP_FRAME_COUNT))
        orig_fps = orig.get(cv2.CAP_PROP_FPS) or 30.0
        summ_frames = int(summ.get(cv2.CAP_PROP_FRAME_COUNT))
        summ_fps = summ.get(cv2.CAP_PROP_FPS) or 30.0

        orig.release()
        summ.release()

        orig_duration = orig_frames / orig_fps if orig_fps > 0 else 0
        summ_duration = summ_frames / summ_fps if summ_fps > 0 else 0
        compression = summ_duration / orig_duration if orig_duration > 0 else 0

        report = {
            "original_duration": round(orig_duration, 2),
            "summary_duration": round(summ_duration, 2),
            "compression_ratio": round(compression, 4),
            "reduction_percentage": round((1 - compression) * 100, 2),
        }

        if output_path:
            Path(output_path).write_text(
                json.dumps(report, indent=2), encoding="utf-8"
            )

        return report

    except Exception as exc:
        LOGGER.exception("Evaluation failed for original=%s summary=%s", original_path, summary_path)
        return None


def evaluate_video(original_path: str, summary_path: str, output_path: str | None = None) -> dict:
    result = _evaluate_summarization(original_path, summary_path, output_path)
    if result is None:
        return {
            "error": "Evaluation failed — check that both video files exist and are valid.",
        }
    return result


def get_video_result(video_name: str) -> dict:
    try:
        output_dir = RESULTS_DIR / video_name
        timeline_file = output_dir / "timeline.json"
        evaluation_file = output_dir / "evaluation.json"
        summary_video = output_dir / "summary.mp4"

        timeline = []
        if timeline_file.exists():
            try:
                timeline = json.loads(timeline_file.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                LOGGER.exception("Failed to read timeline for %s", video_name)

        evaluation = None
        if evaluation_file.exists():
            try:
                evaluation = json.loads(evaluation_file.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                LOGGER.exception("Failed to read evaluation for %s", video_name)

        uploaded_matches = list(UPLOADS_DIR.glob(f"{video_name}.*"))
        source_video_url = None
        if uploaded_matches:
            source_video_url = f"/uploads/{uploaded_matches[0].name}"

        return {
            "video_name": video_name,
            "output_dir": str(output_dir),
            "summary_video": str(summary_video) if (summary_video.exists() and summary_video.stat().st_size > 0) else None,
            "summary_video_url": f"/results/{video_name}/summary.mp4" if (summary_video.exists() and summary_video.stat().st_size > 0) else None,
            "source_video_url": source_video_url,
            "timeline": timeline,
            "evaluation": evaluation,
        }
    except Exception:
        LOGGER.exception("get_video_result failed for %s", video_name)
        raise


# ── Crowd Counting ──────────────────────────────────────────────────────────

DEFAULT_CROWD_CONFIG = {
    "conf_threshold": 0.3,
    "nms_threshold": 0.45,
    "track_threshold": 0.5,
    "track_buffer": 30,
    "match_threshold": 0.8,
    "min_box_area": 10.0,
    "device": "cuda:0",
    "target_gpu_name": "",
    "cuda_memory_fraction": 0.85,
    "use_mixed_precision": True,
}


def crowd_count_video(
    video_path: str | Path,
    output_dir: str | Path | None = None,
    config: dict | None = None,
) -> dict:
    try:
        import torch
        if not hasattr(torch, "cuda"):
            raise RuntimeError("PyTorch is not correctly installed in the active environment.")

        cfg = {**DEFAULT_CROWD_CONFIG, **(config or {})}
        video_path = Path(video_path)
        video_name = video_path.stem

        if output_dir is None:
            output_dir = RESULTS_DIR / video_name
        else:
            output_dir = Path(output_dir)

        output_dir.mkdir(parents=True, exist_ok=True)

        preferred_device = str(cfg.get("device", "auto"))
        memory_fraction = cfg.get("cuda_memory_fraction", 0.85)
        mixed_precision = bool(cfg.get("use_mixed_precision", True))
        logger.info(
            "Crowd counting runtime config: device={}, cuda_memory_fraction={}, mixed_precision={}",
            preferred_device,
            memory_fraction,
            mixed_precision,
        )

        result = count_crowd_in_video(
            video_path=str(video_path),
            output_dir=str(output_dir),
            conf_threshold=cfg["conf_threshold"],
            nms_threshold=cfg["nms_threshold"],
            track_threshold=cfg["track_threshold"],
            track_buffer=cfg["track_buffer"],
            match_threshold=cfg["match_threshold"],
            min_box_area=cfg["min_box_area"],
            device=preferred_device,
            target_gpu_name=cfg["target_gpu_name"],
            cuda_memory_fraction=memory_fraction,
            use_mixed_precision=mixed_precision,
            transcode_output=True,
        )

        annotated_video = output_dir / "crowd_counting.mp4"
        suffix = video_path.suffix or ".mp4"

        annotated_video_url = f"/results/{video_name}/crowd_counting.mp4" if annotated_video.exists() else None

        uploaded_matches = list(UPLOADS_DIR.glob(f"{video_name}.*"))
        source_video_url = None
        if uploaded_matches:
            source_video_url = f"/uploads/{uploaded_matches[0].name}"
        elif (UPLOADS_DIR / f"{video_name}{suffix}").exists():
            source_video_url = f"/uploads/{video_name}{suffix}"

        return {
            "video_name": video_name,
            "total_frames": result.get("total_frames", 0),
            "max_count": result.get("max_count", 0),
            "avg_count": result.get("avg_count", 0.0),
            "unique_objects": result.get("unique_objects", 0),
            "processing_time_sec": result.get("processing_time_sec", 0.0),
            "fps": result.get("fps"),
            "annotated_video": str(annotated_video) if annotated_video.exists() else None,
            "annotated_video_url": annotated_video_url,
            "source_video_url": source_video_url,
            "timeline_file": str(output_dir / "crowd_count.json"),
            "crowd_records": result.get("crowd_records", [])
        }
    except Exception:
        logger.exception("Crowd counting failed for %s", str(video_path))
        raise


def get_crowd_count_result(video_name: str) -> dict:
    try:
        output_dir = RESULTS_DIR / video_name
        stats_file = output_dir / "crowd_count.json"
        annotated_video = output_dir / "crowd_counting.mp4"

        stats = {}
        if stats_file.exists():
            try:
                stats = json.loads(stats_file.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                LOGGER.exception("Failed to read crowd count stats for %s", video_name)

        uploaded_matches = list(UPLOADS_DIR.glob(f"{video_name}.*"))
        source_video_url = None
        if uploaded_matches:
            source_video_url = f"/uploads/{uploaded_matches[0].name}"

        return {
            "video_name": video_name,
            "output_dir": str(output_dir),
            "max_count": stats.get("max_count", 0),
            "avg_count": stats.get("avg_count", 0.0),
            "unique_objects": stats.get("unique_objects", 0),
            "annotated_video_url": f"/results/{video_name}/crowd_counting.mp4" if annotated_video.exists() else None,
            "source_video_url": source_video_url,
            "crowd_records": stats.get("crowd_records", [])
        }
    except Exception:
        LOGGER.exception("get_crowd_count_result failed for %s", video_name)
        raise


# ── File Upload ──────────────────────────────────────────────────────────────

def save_uploaded_video(filename: str, file_object) -> Path:
    original_name = Path(filename).stem
    suffix = Path(filename).suffix.lower() or ".mp4"
    safe_stem = _slugify(original_name) or "uploaded-video"
    safe_name = f"{safe_stem}{suffix}"
    destination = UPLOADS_DIR / safe_name
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

    _CHUNK_SIZE = 64 * 1024
    bytes_written = 0
    try:
        with destination.open("wb") as buffer:
            while True:
                chunk = file_object.read(_CHUNK_SIZE)
                if not chunk:
                    break
                bytes_written += len(chunk)
                if bytes_written > MAX_UPLOAD_SIZE_BYTES:
                    destination.unlink(missing_ok=True)
                    max_mb = MAX_UPLOAD_SIZE_BYTES / (1024 * 1024)
                    raise HTTPException(
                        status_code=413,
                        detail=f"Upload exceeds maximum allowed size of {max_mb:.0f} MB.",
                    )
                buffer.write(chunk)
    except HTTPException:
        raise
    except Exception:
        LOGGER.exception("Failed to save uploaded video %s", filename)
        raise

    return destination
