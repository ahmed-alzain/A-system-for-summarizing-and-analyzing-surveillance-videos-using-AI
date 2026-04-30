from fastapi import APIRouter, File, HTTPException, UploadFile

from .schema import (
    EvaluateVideoRequest,
    EvaluationResponse,
    SummarizeVideoRequest,
    SummarizeVideoResponse,
    VideoResultResponse,
)
from .service import evaluate_video, get_video_result, save_uploaded_video, summarize_video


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
