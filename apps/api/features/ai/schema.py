from typing import Any

from pydantic import BaseModel, Field


class SummarizationConfig(BaseModel):
    min_duration_sec: float = Field(default=2.0, gt=0)
    merge_gap_sec: float = Field(default=5.0, ge=0)
    pre_event_sec: float = Field(default=2.0, ge=0)
    post_event_sec: float = Field(default=4.0, ge=0)
    min_motion_percent: float = Field(default=0.05, ge=0)


class SummarizeVideoRequest(BaseModel):
    video_path: str
    output_dir: str | None = None
    config: SummarizationConfig | None = None


class EvaluateVideoRequest(BaseModel):
    original_path: str
    summary_path: str
    output_path: str | None = None


class TimelineSegment(BaseModel):
    start_time: float
    end_time: float
    duration: float


class SummarizeVideoResponse(BaseModel):
    video_name: str
    total_frames: int
    fps: float | None = None
    width: int | None = None
    height: int | None = None
    motion_frame_count: int = 0
    segment_count: int = 0
    output_dir: str
    summary_video: str | None = None
    summary_video_url: str | None = None
    source_video_url: str | None = None
    timeline_file: str
    evaluation_file: str | None = None
    segments: list[dict[str, Any]] = Field(default_factory=list)
    timeline: list[TimelineSegment] = Field(default_factory=list)


class EvaluationResponse(BaseModel):
    original_duration: float | None = None
    summary_duration: float | None = None
    compression_ratio: float | None = None
    reduction_percentage: float | None = None
    total_events_original: int | None = None
    events_in_summary: int | None = None
    events_matched: int | None = None
    missed_events: int | None = None
    is_loss_detected: bool | None = None
    missed_event_times: list[float] = Field(default_factory=list)
    error: str | None = None


class VideoResultResponse(BaseModel):
    video_name: str
    output_dir: str
    summary_video: str | None = None
    summary_video_url: str | None = None
    source_video_url: str | None = None
    timeline: list[dict[str, Any]] = Field(default_factory=list)
    evaluation: dict[str, Any] | None = None
