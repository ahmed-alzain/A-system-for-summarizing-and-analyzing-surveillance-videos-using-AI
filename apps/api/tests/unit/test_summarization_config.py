"""Tests for :mod:`apps.api.ai.processing.motion_summary.config`.

Covers both the Pydantic API models and the internal dataclasses,
including validation, defaults, and edge cases.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
import yaml

# Module under test
from apps.api.ai.processing.motion_summary.config import (
    AnalysisConfig,
    AppConfig,
    DEFAULT_SUMMARIZATION_CONFIG,
    RecordingConfig,
    RuntimeConfig,
    ScoreWeights,
    ScoreWeightsConfig,
    SummarizationConfig,
    load_config,
)


# ══════════════════════════════════════════════
# Pydantic models  (API-facing)
# ══════════════════════════════════════════════


class TestScoreWeightsConfig:
    def test_defaults(self):
        sw = ScoreWeightsConfig()
        assert sw.area == 0.30
        assert sw.persistence == 0.20
        assert sw.travel == 0.20
        assert sw.coherence == 0.15
        assert sw.direction == 0.15

    def test_custom_values(self):
        sw = ScoreWeightsConfig(area=0.5, persistence=0.5)
        assert sw.area == 0.5
        assert sw.persistence == 0.5
        assert sw.travel == 0.20  # unchanged default

    def test_range_validation(self):
        with pytest.raises(ValueError):
            ScoreWeightsConfig(area=1.5)  # > 1

    def test_negative_validation(self):
        with pytest.raises(ValueError):
            ScoreWeightsConfig(persistence=-0.1)  # < 0


class TestSummarizationConfig:
    def test_default_instance(self):
        cfg = SummarizationConfig()
        # GPU
        assert cfg.use_gpu is False
        # Analysis
        assert cfg.width == 640
        assert cfg.analysis_fps == 8.0
        assert cfg.warmup_seconds == 15.0
        assert cfg.background_history == 500
        assert cfg.var_threshold == 20.0
        assert cfg.detect_shadows is True
        assert cfg.min_blob_area_ratio == 0.0015
        assert cfg.score_threshold == 0.52
        # Recording
        assert cfg.pre_seconds == 2.0
        assert cfg.post_seconds == 4.0
        assert cfg.min_event_seconds == 1.0
        assert cfg.max_event_seconds == 180.0
        assert cfg.jpeg_quality == 85
        assert cfg.codec == "mp4v"
        assert cfg.default_fps == 15.0
        # Weights optional by default
        assert cfg.weights is None

    def test_use_gpu_enabled(self):
        cfg = SummarizationConfig(use_gpu=True)
        assert cfg.use_gpu is True

    def test_with_weights(self):
        cfg = SummarizationConfig(
            weights=ScoreWeightsConfig(area=0.5, persistence=0.3)
        )
        assert cfg.weights is not None
        assert cfg.weights.area == 0.5
        assert cfg.weights.persistence == 0.3

    def test_model_dump_keys(self):
        cfg = SummarizationConfig()
        dumped = cfg.model_dump()
        # Should contain all major groups
        assert "use_gpu" in dumped
        assert "width" in dumped
        assert "pre_seconds" in dumped
        assert "codec" in dumped
        assert "weights" in dumped

    def test_model_dump_with_weights(self):
        cfg = SummarizationConfig(
            weights=ScoreWeightsConfig(area=0.4, persistence=0.3)
        )
        dumped = cfg.model_dump()
        assert dumped["weights"] == {
            "area": 0.4, "persistence": 0.3,
            "travel": 0.20, "coherence": 0.15, "direction": 0.15,
        }

    # ── Field-level validation ──

    def test_width_ge_160(self):
        with pytest.raises(ValueError):
            SummarizationConfig(width=100)

    def test_analysis_fps_gt_0(self):
        with pytest.raises(ValueError):
            SummarizationConfig(analysis_fps=-1)

    def test_score_threshold_range(self):
        with pytest.raises(ValueError):
            SummarizationConfig(score_threshold=1.5)

    def test_open_kernel_range(self):
        with pytest.raises(ValueError):
            SummarizationConfig(open_kernel=50)

    def test_close_kernel_range(self):
        with pytest.raises(ValueError):
            SummarizationConfig(close_kernel=0)

    def test_jpeg_quality_range(self):
        with pytest.raises(ValueError):
            SummarizationConfig(jpeg_quality=150)

    def test_default_fps_gt_0(self):
        with pytest.raises(ValueError):
            SummarizationConfig(default_fps=0)


class TestDEFAULT_SUMMARIZATION_CONFIG:
    def test_is_summarization_config_instance(self):
        assert isinstance(DEFAULT_SUMMARIZATION_CONFIG, SummarizationConfig)

    def test_defaults(self):
        assert DEFAULT_SUMMARIZATION_CONFIG.use_gpu is False
        assert DEFAULT_SUMMARIZATION_CONFIG.pre_seconds == 2.0
        assert DEFAULT_SUMMARIZATION_CONFIG.post_seconds == 4.0

    def test_model_dump(self):
        dumped = DEFAULT_SUMMARIZATION_CONFIG.model_dump()
        assert isinstance(dumped, dict)
        assert dumped["use_gpu"] is False


# ══════════════════════════════════════════════
# Internal dataclasses  (processing layer)
# ══════════════════════════════════════════════


class TestScoreWeights:
    def test_defaults(self):
        sw = ScoreWeights()
        assert sw.area == 0.30
        assert sw.persistence == 0.20
        assert sw.travel == 0.20
        assert sw.coherence == 0.15
        assert sw.direction == 0.15

    def test_normalized(self):
        sw = ScoreWeights(area=0.5, persistence=0.5, travel=0, coherence=0, direction=0)
        n = sw.normalized()
        # area + persistence should each be 0.5 now (50% each)
        assert n.area == pytest.approx(0.5)
        assert n.persistence == pytest.approx(0.5)
        # remaining should be 0
        assert n.travel == 0
        assert n.coherence == 0
        assert n.direction == 0

    def test_normalized_all_positive(self):
        sw = ScoreWeights(area=1, persistence=1, travel=1, coherence=1, direction=1)
        n = sw.normalized()
        assert n.area == pytest.approx(0.2)
        assert n.persistence == pytest.approx(0.2)
        assert n.travel == pytest.approx(0.2)
        assert n.coherence == pytest.approx(0.2)
        assert n.direction == pytest.approx(0.2)

    def test_normalized_raises_on_zero_total(self):
        with pytest.raises(ValueError, match="positive"):
            ScoreWeights(area=0, persistence=0, travel=0, coherence=0, direction=0).normalized()


class TestAnalysisConfig:
    def test_defaults(self):
        cfg = AnalysisConfig()
        assert cfg.width == 640
        assert cfg.fps == 8.0
        assert cfg.weights.area == 0.30
        assert cfg.weights.persistence == 0.20


class TestRecordingConfig:
    def test_defaults(self):
        cfg = RecordingConfig()
        assert cfg.pre_seconds == 2.0
        assert cfg.post_seconds == 4.0
        assert cfg.codec == "mp4v"


class TestRuntimeConfig:
    def test_defaults(self):
        cfg = RuntimeConfig()
        assert cfg.reconnect_seconds == 3.0
        assert cfg.preview is False
        assert cfg.log_level == "INFO"


class TestAppConfig:
    def test_defaults(self):
        cfg = AppConfig(source="test.mp4")
        assert cfg.source == "test.mp4"
        assert isinstance(cfg.analysis, AnalysisConfig)
        assert isinstance(cfg.recording, RecordingConfig)
        assert isinstance(cfg.runtime, RuntimeConfig)

    def test_custom_analysis(self):
        analysis = AnalysisConfig(width=320, fps=15)
        cfg = AppConfig(source="test.mp4", analysis=analysis)
        assert cfg.analysis.width == 320
        assert cfg.analysis.fps == 15.0


# ══════════════════════════════════════════════
# YAML loading & validation
# ══════════════════════════════════════════════


class TestLoadConfig:
    def write_config(self, content: dict) -> Path:
        tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        )
        yaml.dump(content, tmp)
        tmp.close()
        return Path(tmp.name)

    def test_load_minimal(self):
        path = self.write_config({"source": "rtsp://camera:554/stream"})
        cfg = load_config(str(path))
        assert cfg.source == "rtsp://camera:554/stream"
        assert isinstance(cfg.analysis, AnalysisConfig)
        path.unlink()

    def test_load_full(self):
        path = self.write_config({
            "source": "video.mp4",
            "output_dir": "./custom_output",
            "analysis": {"width": 320, "fps": 15},
            "recording": {"pre_seconds": 5.0},
            "runtime": {"preview": True},
        })
        cfg = load_config(str(path))
        assert cfg.source == "video.mp4"
        assert cfg.output_dir == Path("./custom_output")
        assert cfg.analysis.width == 320
        assert cfg.recording.pre_seconds == 5.0
        assert cfg.runtime.preview is True
        path.unlink()

    def test_missing_source_raises(self):
        path = self.write_config({"output_dir": "./output"})
        with pytest.raises(ValueError, match="source"):
            load_config(str(path))
        path.unlink()

    def test_non_existent_file_raises(self):
        with pytest.raises(FileNotFoundError):
            load_config("/nonexistent/config.yaml")


class TestValidate:
    """Tests for the internal ``_validate`` function."""

    # Import once at class level
    from apps.api.ai.processing.motion_summary.config import _validate  # type: ignore[import]

    def test_width_too_small_raises(self):
        cfg = AppConfig(source="x", analysis=AnalysisConfig(width=100))
        with pytest.raises(ValueError, match="width"):
            self._validate(cfg)

    def test_negative_durations_raises(self):
        cfg = AppConfig(source="x", recording=RecordingConfig(pre_seconds=-1))
        with pytest.raises(ValueError, match="Recording durations"):
            self._validate(cfg)

    def test_hotspot_penalty_out_of_range(self):
        cfg = AppConfig(source="x", analysis=AnalysisConfig(hotspot_penalty=2.0))
        with pytest.raises(ValueError, match="hotspot_penalty"):
            self._validate(cfg)

    def test_kernel_size_zero(self):
        cfg = AppConfig(source="x", analysis=AnalysisConfig(open_kernel=0))
        with pytest.raises(ValueError, match="kernel"):
            self._validate(cfg)

    def test_min_total_exceeds_area_full(self):
        cfg = AppConfig(
            source="x",
            analysis=AnalysisConfig(
                min_total_area_ratio=0.5, area_full_score_ratio=0.3
            ),
        )
        with pytest.raises(ValueError, match="min_total_area_ratio"):
            self._validate(cfg)
