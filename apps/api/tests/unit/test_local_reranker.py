from __future__ import annotations

import os
from pathlib import Path
import pytest

from apps.api.features.ai.sentrysearch.local_reranker import (
    LocalReranker,
    QwenReranker,
    RERANK_MODEL_ALIASES,
    VLM_IMAGE_PATCH_SIZE,
    MAX_NEW_TOKENS,
)
from apps.api.features.ai.sentrysearch.local_embedder import LocalModelError
from apps.api.features.ai.sentrysearch.reranker import parse_rerank_response, RerankScore


def test_local_reranker_constants():
    assert VLM_IMAGE_PATCH_SIZE == 16
    assert MAX_NEW_TOKENS == 128
    assert "vlm" in RERANK_MODEL_ALIASES
    assert "vlm2b" in RERANK_MODEL_ALIASES
    assert "vlm8b" in RERANK_MODEL_ALIASES


def test_local_reranker_init():
    reranker = LocalReranker(model_name="vlm", quantize=False)
    assert reranker._quantize is False
    assert reranker._model is None
    assert reranker._processor is None
    # Verify backward compatibility alias
    assert QwenReranker is LocalReranker


def test_trim_generated_ids():
    input_ids = [[1, 2, 3], [4, 5]]
    generated_ids = [[1, 2, 3, 100, 101], [4, 5, 200]]
    trimmed = LocalReranker._trim_generated_ids(input_ids, generated_ids)
    assert trimmed == [[100, 101], [200]]


def test_score_nonexistent_clip(tmp_path):
    reranker = LocalReranker(model_name="vlm")
    fake_clip = tmp_path / "nonexistent.mp4"
    
    # Mock model loading to avoid loading actual weights in unit test
    reranker._model = "mock_model"
    reranker._processor = "mock_processor"
    reranker._process_vision_info = lambda *args, **kwargs: None

    with pytest.raises(LocalModelError, match="Clip file not found"):
        reranker.score("person walking", str(fake_clip))


def test_parse_rerank_response_valid():
    text = '```json\n{"rerank_match": true, "rerank_confidence": 0.85}\n```'
    score = parse_rerank_response(text)
    assert score is not None
    assert score.rerank_match is True
    assert score.rerank_confidence == 0.85


def test_parse_rerank_response_invalid():
    text = "invalid json response"
    score = parse_rerank_response(text)
    assert score is None
