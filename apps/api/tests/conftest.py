"""Shared test fixtures, mocks, and helpers for the API test suite."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


# ──────────────────────────────────────────────
# Temporary directories
# ──────────────────────────────────────────────


@pytest.fixture
def tmp_result_dir() -> Path:
    """Provide a temporary directory that mimics a ``results/{video_name}`` folder."""
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


@pytest.fixture
def tmp_upload_dir() -> Path:
    """Provide a temporary directory that mimics the uploads folder."""
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


# ──────────────────────────────────────────────
# JSON fixtures for result files
# ──────────────────────────────────────────────


@pytest.fixture
def sample_timeline() -> list[dict]:
    return [
        {"start_time": 0.0, "end_time": 5.0, "duration": 5.0, "peak_score": 0.85},
        {"start_time": 12.0, "end_time": 18.5, "duration": 6.5, "peak_score": 0.72},
    ]


@pytest.fixture
def sample_evaluation() -> dict:
    return {
        "original_duration": 120.0,
        "summary_duration": 15.0,
        "compression_ratio": 0.125,
        "reduction_percentage": 87.5,
    }


@pytest.fixture
def sample_crowd_stats() -> dict:
    return {
        "video_name": "test_video",
        "total_frames": 500,
        "max_count": 12,
        "avg_count": 5.3,
        "unique_objects": 8,
        "processing_time_sec": 15.2,
        "fps": 30.0,
        "crowd_records": [
            {"frame_id": 1, "timestamp": 0.0, "count": 3},
            {"frame_id": 150, "timestamp": 5.0, "count": 8},
            {"frame_id": 300, "timestamp": 10.0, "count": 12},
        ],
    }


# ──────────────────────────────────────────────
# Mock helpers
# ──────────────────────────────────────────────


def write_json_fixture(directory: Path, filename: str, data) -> Path:
    """Write *data* as JSON into *directory* / *filename* and return the path."""
    path = directory / filename
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


@pytest.fixture
def mock_cv2_videocapture():
    """Mock cv2.VideoCapture to avoid needing actual video files.

    Usage::

        def test_something(mock_cv2_videocapture):
            cap = mock_cv2_videocapture.return_value
            cap.isOpened.return_value = True
            # …
    """
    with patch("cv2.VideoCapture") as mock:
        instance = MagicMock()
        instance.isOpened.return_value = True
        instance.get.side_effect = lambda prop: {
            5: 30.0,  # CAP_PROP_FPS
            7: 300,   # CAP_PROP_FRAME_COUNT
            3: 640,   # CAP_PROP_FRAME_WIDTH
            4: 480,   # CAP_PROP_FRAME_HEIGHT
        }.get(prop, 0.0)
        instance.read.return_value = (False, None)  # no frames
        mock.return_value = instance
        yield mock
