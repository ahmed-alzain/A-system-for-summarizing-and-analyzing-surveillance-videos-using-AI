"""Tests for :mod:`apps.api.features.ai.schema`.

Validates Pydantic request / response model creation, serialisation,
and field-level constraints.
"""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from apps.api.features.ai.schema import (
    CrowdCountConfig,
    CrowdCountRequest,
    CrowdCountResponse,
    CrowdCountResultResponse,
    CrowdRecord,
    EvaluateVideoRequest,
    EvaluationResponse,
    SummarizationConfig,
    SummarizeVideoRequest,
    SummarizeVideoResponse,
    TimelineSegment,
    VideoResultResponse,
)


# ══════════════════════════════════════════════
# SummarizeVideoRequest
# ══════════════════════════════════════════════


class TestSummarizeVideoRequest:
    def test_minimal(self):
        req = SummarizeVideoRequest(video_path="/videos/test.mp4")
        assert req.video_path == "/videos/test.mp4"
        assert req.output_dir is None
        assert req.config is None

    def test_with_config(self):
        req = SummarizeVideoRequest(
            video_path="/videos/test.mp4",
            config=SummarizationConfig(use_gpu=True, score_threshold=0.7),
        )
        assert req.config is not None
        assert req.config.use_gpu is True
        assert req.config.score_threshold == 0.7

    def test_video_path_required(self):
        with pytest.raises(ValidationError):
            SummarizeVideoRequest()  # type: ignore[call-arg]


# ══════════════════════════════════════════════
# EvaluateVideoRequest
# ══════════════════════════════════════════════


class TestEvaluateVideoRequest:
    def test_minimal(self):
        req = EvaluateVideoRequest(
            original_path="/videos/orig.mp4",
            summary_path="/videos/summary.mp4",
        )
        assert req.original_path == "/videos/orig.mp4"
        assert req.summary_path == "/videos/summary.mp4"

    def test_with_output_path(self):
        req = EvaluateVideoRequest(
            original_path="/videos/orig.mp4",
            summary_path="/videos/summary.mp4",
            output_path="/videos/eval.json",
        )
        assert req.output_path == "/videos/eval.json"


# ══════════════════════════════════════════════
# TimelineSegment
# ══════════════════════════════════════════════


class TestTimelineSegment:
    def test_minimal(self):
        seg = TimelineSegment(start_time=0.0, end_time=10.0, duration=10.0)
        assert seg.start_time == 0.0
        assert seg.end_time == 10.0
        assert seg.duration == 10.0
        assert seg.peak_score is None

    def test_with_peak_score(self):
        seg = TimelineSegment(
            start_time=5.0, end_time=15.0, duration=10.0, peak_score=0.85
        )
        assert seg.peak_score == 0.85


# ══════════════════════════════════════════════
# SummarizeVideoResponse
# ══════════════════════════════════════════════


class TestSummarizeVideoResponse:
    @staticmethod
    def minimal_data() -> dict[str, Any]:
        return {
            "video_name": "test",
            "total_frames": 100,
            "output_dir": "/results/test",
            "timeline_file": "/results/test/timeline.json",
        }

    def test_minimal(self):
        resp = SummarizeVideoResponse(**self.minimal_data())
        assert resp.video_name == "test"
        assert resp.total_frames == 100
        assert resp.timeline == []

    def test_with_timeline(self):
        data = self.minimal_data()
        data["timeline"] = [
            TimelineSegment(start_time=0.0, end_time=5.0, duration=5.0)
        ]
        resp = SummarizeVideoResponse(**data)
        assert len(resp.timeline) == 1
        assert resp.timeline[0].duration == 5.0


# ══════════════════════════════════════════════
# EvaluationResponse
# ══════════════════════════════════════════════


class TestEvaluationResponse:
    def test_empty(self):
        resp = EvaluationResponse()
        assert resp.original_duration is None
        assert resp.error is None

    def test_with_data(self):
        resp = EvaluationResponse(
            original_duration=120.0,
            summary_duration=15.0,
            compression_ratio=0.125,
            reduction_percentage=87.5,
        )
        assert resp.original_duration == 120.0
        assert resp.reduction_percentage == 87.5

    def test_with_error(self):
        resp = EvaluationResponse(error="Files not found")
        assert resp.error == "Files not found"


# ══════════════════════════════════════════════
# VideoResultResponse
# ══════════════════════════════════════════════


class TestVideoResultResponse:
    def test_minimal(self):
        resp = VideoResultResponse(
            video_name="test",
            output_dir="/results/test",
        )
        assert resp.summary_video is None

    def test_with_results(self):
        resp = VideoResultResponse(
            video_name="test",
            output_dir="/results/test",
            summary_video_url="/results/test/summary.mp4",
            timeline=[{"start_time": 0.0, "end_time": 5.0}],
        )
        assert resp.summary_video_url == "/results/test/summary.mp4"
        assert len(resp.timeline) == 1


# ══════════════════════════════════════════════
# Crowd Counting Schemas
# ══════════════════════════════════════════════


class TestCrowdCountConfig:
    def test_defaults(self):
        cfg = CrowdCountConfig()
        assert cfg.conf_threshold == 0.3
        assert cfg.nms_threshold == 0.45
        assert cfg.track_threshold == 0.5
        assert cfg.track_buffer == 30
        assert cfg.match_threshold == 0.8
        assert cfg.min_box_area == 10.0
        assert cfg.device == "cuda:0"
        assert cfg.use_mixed_precision is True

    def test_custom(self):
        cfg = CrowdCountConfig(conf_threshold=0.5, track_buffer=60)
        assert cfg.conf_threshold == 0.5
        assert cfg.track_buffer == 60

    def test_out_of_range(self):
        with pytest.raises(ValidationError):
            CrowdCountConfig(conf_threshold=2.0)


class TestCrowdCountRequest:
    def test_minimal(self):
        req = CrowdCountRequest(video_path="/videos/test.mp4")
        assert req.video_path == "/videos/test.mp4"

    def test_with_config(self):
        req = CrowdCountRequest(
            video_path="/videos/test.mp4",
            config=CrowdCountConfig(conf_threshold=0.5),
        )
        assert req.config is not None
        assert req.config.conf_threshold == 0.5


class TestCrowdRecord:
    def test_basic(self):
        rec = CrowdRecord(frame_id=1, timestamp=0.0, count=5)
        assert rec.frame_id == 1
        assert rec.timestamp == 0.0
        assert rec.count == 5


class TestCrowdCountResponse:
    @staticmethod
    def minimal_data() -> dict[str, Any]:
        return {
            "video_name": "test",
            "total_frames": 500,
            "max_count": 10,
            "avg_count": 4.5,
            "unique_objects": 7,
            "processing_time_sec": 12.3,
            "timeline_file": "/results/test/crowd_count.json",
        }

    def test_minimal(self):
        resp = CrowdCountResponse(**self.minimal_data())
        assert resp.max_count == 10
        assert resp.avg_count == 4.5
        assert resp.fps is None

    def test_with_records(self):
        data = self.minimal_data()
        data["crowd_records"] = [
            CrowdRecord(frame_id=1, timestamp=0.0, count=5)
        ]
        resp = CrowdCountResponse(**data)
        assert len(resp.crowd_records) == 1


class TestCrowdCountResultResponse:
    def test_minimal(self):
        resp = CrowdCountResultResponse(
            video_name="test",
            output_dir="/results/test",
            max_count=10,
            avg_count=4.5,
            unique_objects=7,
        )
        assert resp.annotated_video_url is None
