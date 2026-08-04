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
    SearchIndexRequest,
    SearchIndexResponse,
    SearchQueryRequest,
    SearchQueryResponse,
    SearchStatsResponse,
)
from .service import (
    evaluate_video,
    get_video_result,
    save_uploaded_video,
    summarize_video,
    crowd_count_video,
    get_crowd_count_result,
)
from .search_service import (
    index_video_search,
    search_video_text,
    search_video_image,
    get_search_stats,
    get_indexed_files_list,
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


# ── Search Endpoints (SentrySearch) ──

@router.post("/search/index", response_model=SearchIndexResponse)
def search_index(request: SearchIndexRequest) -> SearchIndexResponse:
    """Index a server-side video file into the SentrySearch ChromaDB vector store."""
    try:
        validate_video_path(request.video_path)
        result = index_video_search(
            video_path=request.video_path,
            chunk_duration=request.chunk_duration,
            overlap=request.overlap,
            backend=request.backend,
        )
        return SearchIndexResponse(**result)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Search indexing failed for {}", request.video_path)
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/search/index-upload", response_model=SearchIndexResponse)
def search_index_upload(
    video: UploadFile = File(...),
    chunk_duration: int = Form(30),
    overlap: int = Form(10),
    backend: str = Form("local"),
    model: str = Form("vlm"),
) -> SearchIndexResponse:
    """Upload a video file and index it immediately into the vector store."""
    try:
        validate_video_upload(video)
        stored_path = save_uploaded_video(video.filename or "search-video.mp4", video.file)
        result = index_video_search(
            video_path=stored_path,
            chunk_duration=chunk_duration,
            overlap=overlap,
            backend=backend,
            model=model,
        )
        return SearchIndexResponse(**result)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Search upload and index failed")
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        video.file.close()


@router.post("/search/index-upload/async")
def search_index_upload_async(
    video: UploadFile = File(...),
    chunk_duration: int = Form(30),
    overlap: int = Form(10),
    backend: str = Form("local"),
    model: str = Form("vlm"),
) -> dict[str, Any]:
    """Upload a video and submit an async indexing job for progress polling."""
    try:
        validate_video_upload(video)
        stored_path = save_uploaded_video(video.filename or "search-video.mp4", video.file)

        from apps.api.workers.local_task_manager import submit_task

        task_id = submit_task(
            index_video_search,
            video_path=stored_path,
            chunk_duration=chunk_duration,
            overlap=overlap,
            backend=backend,
            model=model,
        )
        return {
            "task_id": task_id,
            "status": "submitted",
            "detail": "Task submitted to background thread. Poll GET /ai/tasks/{task_id} for progress.",
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Search async upload and index failed")
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        video.file.close()


@router.post("/search/query", response_model=SearchQueryResponse)
def search_query(request: SearchQueryRequest) -> SearchQueryResponse:
    """Execute a natural language semantic search query over indexed videos."""
    try:
        result = search_video_text(
            query=request.query,
            top_k=request.top_k,
            confidence_threshold=request.confidence_threshold,
            backend=request.backend,
            rerank=request.rerank,
            source_video_name=request.source_video_name,
        )
        return SearchQueryResponse(**result)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Search query failed for: {}", request.query)
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/search/query-image", response_model=SearchQueryResponse)
def search_query_image(
    image: UploadFile = File(...),
    top_k: int = Form(10),
    confidence_threshold: float = Form(0.35),
    backend: str = Form("local"),
    source_video_name: str | None = Form(None),
) -> SearchQueryResponse:
    """Search indexed video footage using an uploaded query image."""
    try:
        stored_img_path = save_uploaded_video(f"query-{image.filename or 'image.jpg'}", image.file)
        result = search_video_image(
            image_path=stored_img_path,
            top_k=top_k,
            confidence_threshold=confidence_threshold,
            backend=backend,
            source_video_name=source_video_name,
        )
        return SearchQueryResponse(**result)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Search image query failed")
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        image.file.close()


@router.get("/search/stats", response_model=SearchStatsResponse)
def search_stats(backend: str = "local") -> SearchStatsResponse:
    """Get vector store statistics for indexed surveillance videos."""
    result = get_search_stats(backend=backend)
    return SearchStatsResponse(**result)


@router.get("/search/files")
def search_indexed_files(backend: str = "local") -> dict[str, list[str]]:
    """Get a list of indexed video files."""
    files = get_indexed_files_list(backend=backend)
    return {"files": files}


