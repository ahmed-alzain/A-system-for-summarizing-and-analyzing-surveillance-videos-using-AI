"""Crowd counting & person tracking using YOLOX + BYTETracker.

This package replaces the former monolithic ``crowd_counter.py``.  It is
split into four focused modules:

* ``detector.py``   – ``TrackerArgs`` and YOLOX model helpers
* ``transcoder.py`` – FFmpeg-based H.264 transcoding
* ``streamer.py``   – live camera / RTSP MJPEG streaming
* ``analyzer.py``   – recorded-video crowd counting pipeline
"""

from __future__ import annotations

import sys
from pathlib import Path

# ── Early bootstrap (must happen before any torch / yolox import) ──────────

# Expose ``apps/api`` so that ``from yolox.…`` imports resolve correctly.
_api_root = str(Path(__file__).resolve().parents[3])
if _api_root not in sys.path:
    sys.path.insert(0, _api_root)

# Select the target GPU and pin ``CUDA_VISIBLE_DEVICES`` before torch loads.
from apps.api.app.torch_runtime import bootstrap_cuda_environment  # noqa: E402

bootstrap_cuda_environment()

# ── Public API ─────────────────────────────────────────────────────────────

from .analyzer import count_crowd_in_video  # noqa: E402
from .streamer import (  # noqa: E402
    active_live_streams,
    stop_live_crowd_count,
    stream_live_crowd_count,
)

__all__ = [
    "active_live_streams",
    "count_crowd_in_video",
    "stop_live_crowd_count",
    "stream_live_crowd_count",
]
