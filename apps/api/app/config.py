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
