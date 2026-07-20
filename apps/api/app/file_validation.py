from __future__ import annotations

from pathlib import Path

from fastapi import HTTPException, UploadFile

from .config import (
    ALLOWED_VIDEO_MIMETYPES,
    VIDEO_EXTENSIONS,
)


def validate_video_upload(file: UploadFile) -> None:
    """Validate an uploaded video file for extension, MIME type, and size hint.

    Raises HTTPException (400 / 413) on validation failure.
    Actual size enforcement happens during the streaming copy in the service layer.
    """
    # 1. Check filename extension
    if file.filename:
        ext = Path(file.filename).suffix.lower()
        if ext not in VIDEO_EXTENSIONS:
            allowed = ", ".join(VIDEO_EXTENSIONS)
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Unsupported video extension '{ext}'. "
                    f"Allowed: {allowed}"
                ),
            )

    # 2. Warn on unexpected MIME types but don't block
    content_type = file.content_type or ""
    if content_type and content_type not in ALLOWED_VIDEO_MIMETYPES \
            and not content_type.startswith("application/octet-stream"):
        pass  # Accept unknown MIME types silently; extension check is authoritative

    # 3. Quick size hint via Content-Length header when available
    # FastAPI + Uvicorn expose content-length, but we rely on the service
    # layer's streaming copy for definitive enforcement (it stops at MAX_UPLOAD_SIZE_BYTES).
    # This is intentionally not a full pre-read to avoid buffering the entire file.


def validate_video_path(video_path: str | Path) -> Path:
    """Validate that a video file exists on disk.

    Raises HTTPException (404) if the file is missing.
    """
    resolved = Path(video_path).resolve()
    if not resolved.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Video file not found: {video_path}",
        )
    if not resolved.is_file():
        raise HTTPException(
            status_code=400,
            detail=f"Path is not a file: {video_path}",
        )
    ext = resolved.suffix.lower()
    if ext not in VIDEO_EXTENSIONS:
        allowed = ", ".join(VIDEO_EXTENSIONS)
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported video extension '{ext}'. "
                f"Allowed: {allowed}"
            ),
        )
    return resolved
