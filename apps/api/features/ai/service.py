import glob
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from apps.api.app.torch_runtime import bootstrap_cuda_environment

bootstrap_cuda_environment()

import torch
from fastapi import HTTPException
from loguru import logger

from apps.api.ai.processing.evaluator import evaluate_summarization
from apps.api.ai.processing.gpu_motion_detector import gpu_detect_motion as detect_motion
from apps.api.ai.processing.motion_detector import extract_segments
from apps.api.ai.processing.crowd_counter import count_crowd_in_video
from apps.api.app.config import (
    DEFAULT_SUMMARIZATION_CONFIG,
    MAX_UPLOAD_SIZE_BYTES,
    RESULTS_DIR,
    UPLOADS_DIR,
    VIDEO_EXTENSIONS,
)


DEFAULT_CONFIG = DEFAULT_SUMMARIZATION_CONFIG.copy()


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


def _build_timeline(segments: list[dict]) -> list[dict]:
    return [
        {
            "start_time": seg["start_time_expanded"],
            "end_time": seg["end_time_expanded"],
            "duration": round(seg["end_time_expanded"] - seg["start_time_expanded"], 2),
        }
        for seg in segments
    ]


def summarize_video(
    video_path: str | Path,
    output_dir: str | Path | None = None,
    config: dict | None = None,
    run_evaluation: bool = True,
) -> dict:
    config = {**DEFAULT_CONFIG, **(config or {})}
    video_path = Path(video_path)
    video_name = video_path.stem

    if output_dir is None:
        output_dir = RESULTS_DIR / video_name
    else:
        output_dir = Path(output_dir)

    output_dir.mkdir(parents=True, exist_ok=True)

    result = detect_motion(
        video_path=str(video_path),
        min_duration_sec=config["min_duration_sec"],
        merge_gap_sec=config["merge_gap_sec"],
        pre_event_sec=config["pre_event_sec"],
        post_event_sec=config["post_event_sec"],
        min_motion_percent=config["min_motion_percent"],
    )

    output_video = output_dir / "summary.mp4"
    if result["segments"]:
        extract_segments(str(video_path), result["segments"], str(output_video))

    timeline = _build_timeline(result.get("segments", []))
    timeline_file = output_dir / "timeline.json"
    with timeline_file.open("w", encoding="utf-8") as file:
        json.dump(timeline, file, indent=2)

    evaluation_file = output_dir / "evaluation.json"
    evaluation_report = None
    if run_evaluation and output_video.exists():
        evaluation_report = evaluate_summarization(
            str(video_path),
            str(output_video),
            str(evaluation_file),
        )

    suffix = video_path.suffix or ".mp4"
    summary_video_url, source_video_url = _result_urls(video_name, suffix)

    return {
        "video_name": video_name,
        "total_frames": result.get("total_frames", 0),
        "fps": result.get("fps"),
        "width": result.get("width"),
        "height": result.get("height"),
        "motion_frame_count": result.get("motion_frame_count", 0),
        "segment_count": len(result.get("segments", [])),
        "output_dir": str(output_dir),
        "summary_video": str(output_video) if output_video.exists() else None,
        "summary_video_url": summary_video_url if output_video.exists() else None,
        "source_video_url": source_video_url if (UPLOADS_DIR / f"{video_name}{suffix}").exists() else None,
        "timeline_file": str(timeline_file),
        "evaluation_file": str(evaluation_file) if evaluation_report else None,
        "segments": result.get("segments", []),
        "timeline": timeline,
    }


def evaluate_video(original_path: str, summary_path: str, output_path: str | None = None) -> dict:
    return evaluate_summarization(original_path, summary_path, output_path)


def get_video_result(video_name: str) -> dict:
    output_dir = RESULTS_DIR / video_name
    timeline_file = output_dir / "timeline.json"
    evaluation_file = output_dir / "evaluation.json"
    summary_video = output_dir / "summary.mp4"

    timeline = []
    if timeline_file.exists():
        timeline = json.loads(timeline_file.read_text(encoding="utf-8"))

    evaluation = None
    if evaluation_file.exists():
        evaluation = json.loads(evaluation_file.read_text(encoding="utf-8"))

    uploaded_matches = list(UPLOADS_DIR.glob(f"{video_name}.*"))
    source_video_url = None
    if uploaded_matches:
        source_video_url = f"/uploads/{uploaded_matches[0].name}"

    return {
        "video_name": video_name,
        "output_dir": str(output_dir),
        "summary_video": str(summary_video) if summary_video.exists() else None,
        "summary_video_url": f"/results/{video_name}/summary.mp4" if summary_video.exists() else None,
        "source_video_url": source_video_url,
        "timeline": timeline,
        "evaluation": evaluation,
    }


def save_uploaded_video(filename: str, file_object) -> Path:
    original_name = Path(filename).stem
    suffix = Path(filename).suffix.lower() or ".mp4"
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    safe_name = f"{_slugify(original_name)}-{timestamp}{suffix}"
    destination = UPLOADS_DIR / safe_name
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

    # Stream the uploaded file with a byte counter to enforce the max upload size
    _CHUNK_SIZE = 64 * 1024  # 64 KB
    bytes_written = 0
    with destination.open("wb") as buffer:
        while True:
            chunk = file_object.read(_CHUNK_SIZE)
            if not chunk:
                break
            bytes_written += len(chunk)
            if bytes_written > MAX_UPLOAD_SIZE_BYTES:
                # Remove the partial file and raise
                destination.unlink(missing_ok=True)
                max_mb = MAX_UPLOAD_SIZE_BYTES / (1024 * 1024)
                raise HTTPException(
                    status_code=413,
                    detail=f"Upload exceeds maximum allowed size of {max_mb:.0f} MB.",
                )
            buffer.write(chunk)

    return destination


# Crowd Counting API Orchestration Service
DEFAULT_CROWD_CONFIG = {
    "conf_threshold": 0.3,
    "nms_threshold": 0.45,
    "track_threshold": 0.5,
    "track_buffer": 30,
    "match_threshold": 0.8,
    "min_box_area": 10.0,
    "device": "cuda:0",
    "target_gpu_name": "NVIDIA GeForce RTX 2050",
    "cuda_memory_fraction": 0.85,
    "use_mixed_precision": True,
}


def crowd_count_video(
    video_path: str | Path,
    output_dir: str | Path | None = None,
    config: dict | None = None,
) -> dict:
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

    # Trigger the crowd counting processor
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
    
    # Check if original uploaded file is stored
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


def get_crowd_count_result(video_name: str) -> dict:
    output_dir = RESULTS_DIR / video_name
    stats_file = output_dir / "crowd_count.json"
    annotated_video = output_dir / "crowd_counting.mp4"

    stats = {}
    if stats_file.exists():
        stats = json.loads(stats_file.read_text(encoding="utf-8"))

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
