from __future__ import annotations

import os
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[3]
VIDEOS_DIR = ROOT_DIR / "Videos"
RESULTS_DIR = ROOT_DIR / "results"
DATA_DIR = ROOT_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"

DEFAULT_SUMMARIZATION_CONFIG = {
    "min_duration_sec": 2.0,
    "merge_gap_sec": 5.0,
    "pre_event_sec": 2.0,
    "post_event_sec": 4.0,
    "min_motion_percent": 0.05,
}

VIDEO_EXTENSIONS = [".mp4", ".avi", ".mov", ".mkv"]
ALLOWED_VIDEO_MIMETYPES = {
    "video/mp4",
    "video/x-msvideo",  # .avi
    "video/quicktime",  # .mov
    "video/x-matroska",  # .mkv
}

# --- Security Settings ---
# Read API key from environment; if not set, auth is disabled for development
API_KEY: str | None = os.environ.get("SURVEILLANCE_API_KEY") or None
API_KEY_NAME: str = "X-API-Key"

# --- Rate Limiting ---
RATE_LIMIT_ENABLED: bool = os.environ.get("SURVEILLANCE_RATE_LIMIT_ENABLED", "true").lower() == "true"
RATE_LIMIT_DEFAULT: str = os.environ.get("SURVEILLANCE_RATE_LIMIT", "30/minute")

# --- File Upload Limits ---
MAX_UPLOAD_SIZE_MB: int = int(os.environ.get("SURVEILLANCE_MAX_UPLOAD_MB", "500"))
MAX_UPLOAD_SIZE_BYTES: int = MAX_UPLOAD_SIZE_MB * 1024 * 1024

# --- Background Tasks (Celery) ---
CELERY_BROKER_URL: str = os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_RESULT_BACKEND: str = os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
