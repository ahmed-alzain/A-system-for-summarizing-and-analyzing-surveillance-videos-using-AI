from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


# ──────────────────────────────────────────────
# Pydantic models (API-facing, single source of truth)
# ──────────────────────────────────────────────


class ScoreWeightsConfig(BaseModel):
    """Weights for the 5 motion-scoring components (must sum to ~1.0).

    Pydantic counterpart of the internal ``ScoreWeights`` dataclass.
    """
    area: float = Field(default=0.30, ge=0, le=1)
    persistence: float = Field(default=0.20, ge=0, le=1)
    travel: float = Field(default=0.20, ge=0, le=1)
    coherence: float = Field(default=0.15, ge=0, le=1)
    direction: float = Field(default=0.15, ge=0, le=1)


class SummarizationConfig(BaseModel):
    """
    Unified summarisation configuration — single source of truth for
    every layer (API schema, service logic, motion detector, recorder).

    All defaults mirror the internal dataclasses (AnalysisConfig /
    RecordingConfig) so callers may override only what they need.
    """

    # ── GPU ──
    use_gpu: bool = Field(
        default=False,
        description="Use GPU (CUDA) acceleration for motion detection",
    )

    # ── Analysis / detection (→ AnalysisConfig) ──
    width: int = Field(default=640, ge=160)
    analysis_fps: float = Field(default=8.0, gt=0)
    warmup_seconds: float = Field(default=15.0, ge=0)
    background_history: int = Field(default=500, ge=10)
    var_threshold: float = Field(default=20.0, ge=1)
    detect_shadows: bool = Field(default=True)

    min_blob_area_ratio: float = Field(default=0.0015, ge=0, le=1)
    min_total_area_ratio: float = Field(default=0.0025, ge=0, le=1)
    area_full_score_ratio: float = Field(default=0.030, ge=0, le=1)
    max_global_change_ratio: float = Field(default=0.65, ge=0, le=1)

    min_persistence_frames: int = Field(default=3, ge=1)
    persistence_full_score_frames: int = Field(default=8, ge=1)
    reset_after_missing_frames: int = Field(default=2, ge=1)

    hotspot_learning_rate: float = Field(default=0.003, ge=0, le=1)
    hotspot_penalty: float = Field(default=0.65, ge=0, le=1)

    open_kernel: int = Field(default=3, ge=1, le=31)
    close_kernel: int = Field(default=9, ge=1, le=31)
    score_threshold: float = Field(default=0.52, ge=0, le=1)

    weights: ScoreWeightsConfig | None = None

    # ── Recording (→ RecordingConfig) ──
    pre_seconds: float = Field(default=2.0, ge=0)
    post_seconds: float = Field(default=4.0, ge=0)
    min_event_seconds: float = Field(default=1.0, ge=0)
    max_event_seconds: float = Field(default=180.0, ge=1)
    jpeg_quality: int = Field(default=85, ge=1, le=100)
    codec: str = Field(default="mp4v")
    default_fps: float = Field(default=15.0, gt=0)


#: Shorthand convenience — callers that just want the stock defaults
#: can ``from .config import DEFAULT_SUMMARIZATION_CONFIG``.
DEFAULT_SUMMARIZATION_CONFIG: SummarizationConfig = SummarizationConfig()


# ──────────────────────────────────────────────
# Internal dataclasses (processing layer)
# ──────────────────────────────────────────────


@dataclass(slots=True)
class ScoreWeights:
    area: float = 0.30
    persistence: float = 0.20
    travel: float = 0.20
    coherence: float = 0.15
    direction: float = 0.15

    def normalized(self) -> "ScoreWeights":
        total = self.area + self.persistence + self.travel + self.coherence + self.direction
        if total <= 0:
            raise ValueError("At least one score weight must be positive")
        return ScoreWeights(
            area=self.area / total,
            persistence=self.persistence / total,
            travel=self.travel / total,
            coherence=self.coherence / total,
            direction=self.direction / total,
        )


@dataclass(slots=True)
class AnalysisConfig:
    width: int = 640
    fps: float = 8.0
    warmup_seconds: float = 15.0
    background_history: int = 500
    var_threshold: float = 20.0
    detect_shadows: bool = True
    min_blob_area_ratio: float = 0.0015
    min_total_area_ratio: float = 0.0025
    area_full_score_ratio: float = 0.030
    max_global_change_ratio: float = 0.65
    min_persistence_frames: int = 3
    persistence_full_score_frames: int = 8
    reset_after_missing_frames: int = 2
    hotspot_learning_rate: float = 0.003
    hotspot_penalty: float = 0.65
    open_kernel: int = 3
    close_kernel: int = 9
    score_threshold: float = 0.52
    weights: ScoreWeights = field(default_factory=ScoreWeights)


@dataclass(slots=True)
class RecordingConfig:
    pre_seconds: float = 2.0
    post_seconds: float = 4.0
    min_event_seconds: float = 1.0
    max_event_seconds: float = 180.0
    jpeg_quality: int = 85
    codec: str = "mp4v"
    default_fps: float = 15.0


@dataclass(slots=True)
class RuntimeConfig:
    reconnect_seconds: float = 3.0
    preview: bool = False
    save_debug_video: bool = False
    log_level: str = "INFO"


@dataclass(slots=True)
class AppConfig:
    source: str
    output_dir: Path = Path("./output")
    analysis: AnalysisConfig = field(default_factory=AnalysisConfig)
    recording: RecordingConfig = field(default_factory=RecordingConfig)
    runtime: RuntimeConfig = field(default_factory=RuntimeConfig)


def _construct(cls: type[Any], values: dict[str, Any] | None) -> Any:
    return cls(**(values or {}))


def load_config(path: str | Path) -> AppConfig:
    config_path = Path(path)
    with config_path.open("r", encoding="utf-8") as handle:
        raw = yaml.safe_load(handle) or {}

    if not raw.get("source"):
        raise ValueError("The configuration must contain a non-empty 'source'")

    analysis_raw = dict(raw.get("analysis") or {})
    analysis_raw["weights"] = _construct(ScoreWeights, analysis_raw.get("weights")).normalized()

    config = AppConfig(
        source=str(raw["source"]),
        output_dir=Path(raw.get("output_dir", "./output")),
        analysis=_construct(AnalysisConfig, analysis_raw),
        recording=_construct(RecordingConfig, raw.get("recording")),
        runtime=_construct(RuntimeConfig, raw.get("runtime")),
    )
    _validate(config)
    return config


def _validate(config: AppConfig) -> None:
    a = config.analysis
    r = config.recording
    if a.width < 160 or a.fps <= 0:
        raise ValueError("analysis.width must be >= 160 and analysis.fps must be > 0")
    for name in (
        "min_blob_area_ratio",
        "min_total_area_ratio",
        "area_full_score_ratio",
        "max_global_change_ratio",
        "hotspot_learning_rate",
        "hotspot_penalty",
        "score_threshold",
    ):
        value = getattr(a, name)
        if not 0 <= value <= 1:
            raise ValueError(f"analysis.{name} must be between 0 and 1")
    if a.min_total_area_ratio > a.area_full_score_ratio:
        raise ValueError("min_total_area_ratio must be <= area_full_score_ratio")
    if a.open_kernel < 1 or a.close_kernel < 1:
        raise ValueError("Morphology kernel sizes must be >= 1")
    if r.pre_seconds < 0 or r.post_seconds < 0 or r.min_event_seconds < 0:
        raise ValueError("Recording durations cannot be negative")
    if not 1 <= r.jpeg_quality <= 100:
        raise ValueError("recording.jpeg_quality must be from 1 to 100")
