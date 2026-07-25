"""Significant motion summarizer — advanced motion detection & event recording."""

from .config import (
    AppConfig,
    AnalysisConfig,
    DEFAULT_SUMMARIZATION_CONFIG,
    RecordingConfig,
    RuntimeConfig,
    ScoreWeights,
    ScoreWeightsConfig,
    SummarizationConfig,
    load_config,
)
from .detector import (
    SignificantMotionDetector,
    MotionFeatures,
    MotionResult,
)
from .gpu_detector import GpuSignificantMotionDetector
from .pipeline import VideoPipeline
from .recorder import EventRecorder
from .summarizer import build_summary

__version__ = "0.1.0"

__all__ = [
    "AppConfig",
    "AnalysisConfig",
    "DEFAULT_SUMMARIZATION_CONFIG",
    "RecordingConfig",
    "RuntimeConfig",
    "ScoreWeights",
    "ScoreWeightsConfig",
    "SummarizationConfig",
    "load_config",
    "SignificantMotionDetector",
    "GpuSignificantMotionDetector",
    "MotionFeatures",
    "MotionResult",
    "VideoPipeline",
    "EventRecorder",
    "build_summary",
]
