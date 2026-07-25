from __future__ import annotations

import traceback
import json
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from loguru import logger
from fastapi.responses import StreamingResponse

from apps.api.ai.processing.crowd_counter import stream_live_crowd_count, stop_live_crowd_count
from apps.api.app.file_validation import validate_video_upload, validate_video_path

from .schema import (
    EvaluateVideoRequest,
    EvaluationResponse,
    SummarizeVideoRequest,
    SummarizeVideoResponse,
    VideoResultResponse,
    CrowdCountRequest,
    CrowdCountResponse,
    CrowdCountResultResponse,
)
from .service import (
    evaluate_video,
    get_video_result,
    save_uploaded_video,
    summarize_video,
    crowd_count_video,
    get_crowd_count_result,
)


router = APIRouter()


@router.post("/summarize", response_model=SummarizeVideoResponse)
def summarize(request: SummarizeVideoRequest) -> SummarizeVideoResponse:
    """Summarize a video by detecting motion events and extracting key segments."""
    try:
        validate_video_path(request.video_path)
        result = summarize_video(
            video_path=request.video_path,
            output_dir=request.output_dir,
            config=request.config.model_dump() if request.config else None,
        )
        return SummarizeVideoResponse(**result)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Summarization failed for {}", request.video_path)
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/summarize-upload", response_model=SummarizeVideoResponse)
def summarize_upload(video: UploadFile = File(...)) -> SummarizeVideoResponse:
    """Upload a video file and summarize it in one request."""
    try:
        validate_video_upload(video)
        stored_path = save_uploaded_video(video.filename or "uploaded-video.mp4", video.file)
        result = summarize_video(video_path=stored_path)
        return SummarizeVideoResponse(**result)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Summarize-upload failed")
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        video.file.close()


# ── Async Upload Endpoint (returns task_id for progress polling) ──

@router.post("/summarize-upload/async")
def summarize_upload_async(
    video: UploadFile = File(...),
    config: str | None = Form(None),
) -> dict[str, Any]:
    """Upload a video and submit an async summarization job.

    Optionally accepts a JSON `config` form field (e.g. `{"use_gpu": true}`).
    Returns a task_id that can be polled via GET /ai/tasks/{task_id}
    for real-time progress (percent + stage).
    """
    try:
        validate_video_upload(video)
        stored_path = save_uploaded_video(video.filename or "uploaded-video.mp4", video.file)

        # Parse optional JSON config from the form field
        parsed_config: dict | None = None
        if config:
            try:
                parsed_config = json.loads(config)
            except json.JSONDecodeError:
                raise HTTPException(status_code=400, detail="Invalid JSON in config field")

        from apps.api.workers.local_task_manager import submit_task

        task_id = submit_task(
            summarize_video,
            video_path=stored_path,
            config=parsed_config,
        )
        return {
            "task_id": task_id,
            "status": "submitted",
            "detail": "Task submitted to background thread. Poll GET /ai/tasks/{task_id} for progress.",
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Summarize-upload-async failed")
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        video.file.close()


@router.post("/evaluate", response_model=EvaluationResponse)
def evaluate(request: EvaluateVideoRequest) -> EvaluationResponse:
    """Evaluate the quality of a video summary against the original."""
    try:
        validate_video_path(request.original_path)
        validate_video_path(request.summary_path)
        result = evaluate_video(
            original_path=request.original_path,
            summary_path=request.summary_path,
            output_path=request.output_path,
        )
        if result.get("error"):
            raise HTTPException(status_code=400, detail=result["error"])
        return EvaluationResponse(**result)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Evaluation failed")
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/results/{video_name}", response_model=VideoResultResponse)
def get_result(video_name: str) -> VideoResultResponse:
    """Retrieve previously computed summarization results for a video."""
    result = get_video_result(video_name)
    if not result["timeline"] and not result["summary_video"] and not result["evaluation"]:
        raise HTTPException(status_code=404, detail="Video result not found")
    return VideoResultResponse(**result)


# ── Async Processing Endpoints (in-memory) ──

@router.post("/summarize/async")
def summarize_async(request: SummarizeVideoRequest) -> dict[str, Any]:
    """Submit a summarization job to the background task queue (in-memory)."""
    try:
        validate_video_path(request.video_path)
        from apps.api.workers.local_task_manager import submit_task
        from apps.api.features.ai.service import summarize_video

        task_id = submit_task(
            summarize_video,
            video_path=request.video_path,
            output_dir=request.output_dir,
            config=request.config.model_dump() if request.config else None,
        )
        return {
            "task_id": task_id,
            "status": "submitted",
            "detail": "Task submitted to background thread. Poll GET /ai/tasks/{task_id} for status.",
        }
    except Exception as exc:
        logger.exception("Failed to submit async summarization")
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/tasks/{task_id}")
def get_task_status(task_id: str) -> dict[str, Any]:
    """Poll the status of an async task (includes progress % + stage)."""
    try:
        from apps.api.workers.local_task_manager import get_task_status as _get_status
        return _get_status(task_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found: {exc}") from exc


# ── Crowd Counting Endpoints ──

@router.post("/crowd-count", response_model=CrowdCountResponse)
def crowd_count(request: CrowdCountRequest) -> CrowdCountResponse:
    """Run crowd counting on a video file specified by path."""
    try:
        validate_video_path(request.video_path)
        result = crowd_count_video(
            video_path=request.video_path,
            output_dir=request.output_dir,
            config=request.config.model_dump() if request.config else None,
        )
        return CrowdCountResponse(**result)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Crowd count failed for {}", request.video_path)
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/crowd-count-upload", response_model=CrowdCountResponse)
def crowd_count_upload(video: UploadFile = File(...)) -> CrowdCountResponse:
    """Upload a video file and run crowd counting in one request."""
    try:
        validate_video_upload(video)
        stored_path = save_uploaded_video(video.filename or "uploaded-video.mp4", video.file)
        result = crowd_count_video(video_path=stored_path)
        return CrowdCountResponse(**result)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Crowd count upload failed")
        traceback.print_exc()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        video.file.close()


@router.post("/crowd-count/async")
def crowd_count_async(request: CrowdCountRequest) -> dict[str, Any]:
    """Submit a crowd counting job to the background task queue (in-memory)."""
    try:
        validate_video_path(request.video_path)
        from apps.api.workers.local_task_manager import submit_task
        from apps.api.features.ai.service import crowd_count_video

        task_id = submit_task(
            crowd_count_video,
            video_path=request.video_path,
            output_dir=request.output_dir,
            config=request.config.model_dump() if request.config else None,
        )
        return {
            "task_id": task_id,
            "status": "submitted",
            "detail": "Task submitted to background thread. Poll GET /ai/tasks/{task_id} for status.",
        }
    except Exception as exc:
        logger.exception("Failed to submit async crowd count")
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/crowd-count/results/{video_name}", response_model=CrowdCountResultResponse)
def get_crowd_result(video_name: str) -> CrowdCountResultResponse:
    """Retrieve previously computed crowd counting results for a video."""
    result = get_crowd_count_result(video_name)
    if not result["crowd_records"] and not result["annotated_video_url"]:
        raise HTTPException(status_code=404, detail="Crowd counting result not found")
    return CrowdCountResultResponse(**result)


@router.get("/crowd-count/live")
def crowd_count_live(
    source: str = "0",
    device: str = "cuda:0",
    target_gpu_name: str = "NVIDIA GeForce RTX 2050",
    cuda_memory_fraction: float = 0.85,
    use_mixed_precision: bool = True,
) -> StreamingResponse:
    """Streams live MJPEG frames with crowd tracking from a camera or RTSP stream."""
    return StreamingResponse(
        stream_live_crowd_count(
            source=source,
            device=device,
            target_gpu_name=target_gpu_name,
            cuda_memory_fraction=cuda_memory_fraction,
            use_mixed_precision=use_mixed_precision,
        ),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


@router.get("/crowd-count/live/count")
def crowd_count_live_get_count(source: str = "0") -> dict:
    """Returns the latest live crowd count for the given source.

    Poll this endpoint every ~1.5s from the frontend to show a
    dynamic person count instead of a static fallback value.
    """
    from apps.api.ai.processing.crowd_counter.streamer import get_live_count
    return get_live_count(source=source)


@router.post("/crowd-count/live/stop")
def crowd_count_live_stop(source: str = "0") -> dict:
    """Explicitly releases and shuts down the active live camera stream."""
    return stop_live_crowd_count(source=source)
