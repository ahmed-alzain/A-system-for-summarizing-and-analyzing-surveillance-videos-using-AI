import traceback

from fastapi import APIRouter, File, HTTPException, UploadFile
from loguru import logger
from fastapi.responses import StreamingResponse
from apps.api.ai.processing.crowd_counter import stream_live_crowd_count, stop_live_crowd_count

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
    try:
        result = summarize_video(
            video_path=request.video_path,
            output_dir=request.output_dir,
            config=request.config.model_dump() if request.config else None,
        )
        return SummarizeVideoResponse(**result)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/summarize-upload", response_model=SummarizeVideoResponse)
def summarize_upload(video: UploadFile = File(...)) -> SummarizeVideoResponse:
    try:
        stored_path = save_uploaded_video(video.filename or "uploaded-video.mp4", video.file)
        result = summarize_video(video_path=stored_path)
        return SummarizeVideoResponse(**result)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        video.file.close()


@router.post("/evaluate", response_model=EvaluationResponse)
def evaluate(request: EvaluateVideoRequest) -> EvaluationResponse:
    result = evaluate_video(
        original_path=request.original_path,
        summary_path=request.summary_path,
        output_path=request.output_path,
    )
    if result.get("error"):
        raise HTTPException(status_code=400, detail=result["error"])
    return EvaluationResponse(**result)


@router.get("/results/{video_name}", response_model=VideoResultResponse)
def get_result(video_name: str) -> VideoResultResponse:
    result = get_video_result(video_name)
    if not result["timeline"] and not result["summary_video"] and not result["evaluation"]:
        raise HTTPException(status_code=404, detail="Video result not found")
    return VideoResultResponse(**result)


# Crowd Counting Endpoints
@router.post("/crowd-count", response_model=CrowdCountResponse)
def crowd_count(request: CrowdCountRequest) -> CrowdCountResponse:
    try:
        result = crowd_count_video(
            video_path=request.video_path,
            output_dir=request.output_dir,
            config=request.config.model_dump() if request.config else None,
        )
        return CrowdCountResponse(**result)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/crowd-count-upload", response_model=CrowdCountResponse)
def crowd_count_upload(video: UploadFile = File(...)) -> CrowdCountResponse:
    try:
        stored_path = save_uploaded_video(video.filename or "uploaded-video.mp4", video.file)
        result = crowd_count_video(video_path=stored_path)
        return CrowdCountResponse(**result)
    except Exception as exc:
        logger.exception("Crowd count upload failed")
        traceback.print_exc()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        video.file.close()


@router.get("/crowd-count/results/{video_name}", response_model=CrowdCountResultResponse)
def get_crowd_result(video_name: str) -> CrowdCountResultResponse:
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


@router.post("/crowd-count/live/stop")
def crowd_count_live_stop(source: str = "0") -> dict:
    """Explicitly releases and shuts down the active live camera stream."""
    return stop_live_crowd_count(source=source)
