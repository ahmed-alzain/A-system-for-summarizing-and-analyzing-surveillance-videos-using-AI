from typing import Any

from pydantic import BaseModel, Field

from apps.api.ai.processing.motion_summary.config import (
    ScoreWeightsConfig,
    SummarizationConfig,
)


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
    peak_score: float | None = None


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


# Crowd Counting Schemas (unchanged)
class CrowdCountConfig(BaseModel):
    conf_threshold: float = Field(default=0.3, gt=0, le=1)
    nms_threshold: float = Field(default=0.45, gt=0, le=1)
    track_threshold: float = Field(default=0.5, gt=0, le=1)
    track_buffer: int = Field(default=30, gt=0)
    match_threshold: float = Field(default=0.8, gt=0, le=1)
    min_box_area: float = Field(default=10.0, ge=0)
    device: str = Field(default="cuda:0")
    target_gpu_name: str = Field(default="NVIDIA GeForce RTX 2050")
    cuda_memory_fraction: float = Field(default=0.85, gt=0, le=1)
    use_mixed_precision: bool = Field(default=True)


class CrowdCountRequest(BaseModel):
    video_path: str
    output_dir: str | None = None
    config: CrowdCountConfig | None = None


class CrowdRecord(BaseModel):
    frame_id: int
    timestamp: float
    count: int


class CrowdCountResponse(BaseModel):
    video_name: str
    total_frames: int
    max_count: int
    avg_count: float
    unique_objects: int
    processing_time_sec: float
    fps: float | None = None
    annotated_video: str | None = None
    annotated_video_url: str | None = None
    source_video_url: str | None = None
    timeline_file: str
    crowd_records: list[CrowdRecord] = Field(default_factory=list)


class CrowdCountResultResponse(BaseModel):
    video_name: str
    output_dir: str
    max_count: int
    avg_count: float
    unique_objects: int
    annotated_video_url: str | None = None
    source_video_url: str | None = None
    crowd_records: list[CrowdRecord] = Field(default_factory=list)


# ── Search Schemas (SentrySearch) ──
class SearchIndexRequest(BaseModel):
    video_path: str
    chunk_duration: int = 30
    overlap: int = 10
    backend: str = "local"


class SearchIndexResponse(BaseModel):
    message: str
    indexed_chunks: int
    indexed_files: int
    total_chunks: int
    video_name: str


class SearchQueryRequest(BaseModel):
    query: str
    top_k: int = 10
    confidence_threshold: float = 0.35
    backend: str = "local"
    rerank: bool = True
    source_video_name: str | None = None



class SearchResultItem(BaseModel):
    id: str
    video_name: str
    timestamp_start: float
    timestamp_end: float
    time_range_str: str
    confidence_score: float
    score_percentage: int
    clip_url: str | None = None
    clip_path: str | None = None
    source_video_url: str | None = None
    description: str | None = None
    yolo_detected_people: int | None = None
    yolo_unique_tracks: int | None = None
    yolo_moving_tracks: int | None = None
    yolo_confidence: float | None = None


class SearchQueryResponse(BaseModel):
    query: str
    total_matches: int
    results: list[SearchResultItem] = Field(default_factory=list)


class SearchStatsResponse(BaseModel):
    total_chunks: int
    total_files: int
    vector_store_path: str
    indexed_filenames: list[str] = Field(default_factory=list)

