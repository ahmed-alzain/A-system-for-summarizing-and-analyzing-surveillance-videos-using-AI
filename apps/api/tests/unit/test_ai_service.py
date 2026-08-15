import json
import shutil
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from apps.api.features.ai.service import (
    _slugify,
    evaluate_video,
    find_videos,
    get_crowd_count_result,
    get_video_result,
    save_uploaded_video,
)


# ── _slugify ─────────────────────────────────────────────────────────────────


class TestSlugify:
    def test_basic(self):
        assert _slugify("Hello World") == "hello-world"

    def test_with_special_chars(self):
        assert _slugify("My Video (2024).mp4") == "my-video-2024--mp4"

    def test_empty_falls_back(self):
        assert _slugify("!!!") == "video"

    def test_already_slug(self):
        assert _slugify("hello-world") == "hello-world"


# ── find_videos ──────────────────────────────────────────────────────────────


def test_find_videos_returns_supported_files():
    tmp_path = Path("data/cache") / f"test-videos-{uuid.uuid4().hex}"
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "sample.mp4").write_bytes(b"")
    (tmp_path / "ignore.txt").write_text("x", encoding="utf-8")

    videos = find_videos(tmp_path)

    assert len(videos) == 1
    assert videos[0].endswith("sample.mp4")
    shutil.rmtree(tmp_path)


def test_find_videos_empty_directory(tmp_path: Path):
    videos = find_videos(tmp_path)
    assert videos == []


def test_find_videos_returns_only_video_extensions():
    tmp_path = Path("data/cache") / f"test-videos-{uuid.uuid4().hex}"
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "a.mp4").write_bytes(b"")
    (tmp_path / "b.avi").write_bytes(b"")
    (tmp_path / "c.mov").write_bytes(b"")
    (tmp_path / "d.mkv").write_bytes(b"")
    (tmp_path / "e.txt").write_text("x", encoding="utf-8")

    videos = find_videos(tmp_path)
    assert len(videos) == 4
    shutil.rmtree(tmp_path)


# ── get_video_result ─────────────────────────────────────────────────────────


def test_get_video_result_handles_missing_result():
    result = get_video_result("missing-video")

    assert result["timeline"] == []
    assert result["summary_video"] is None
    assert result["evaluation"] is None


def test_get_video_result_with_timeline(tmp_result_dir, sample_timeline, monkeypatch):
    import apps.api.features.ai.service as svc
    monkeypatch.setattr(svc, "RESULTS_DIR", tmp_result_dir.parent)

    video_dir = tmp_result_dir / "test-video"
    video_dir.mkdir()
    (video_dir / "timeline.json").write_text(
        json.dumps(sample_timeline), encoding="utf-8"
    )

    result = get_video_result("test-video")
    assert len(result["timeline"]) == 2
    assert result["timeline"][0]["start_time"] == 0.0


# ── evaluate_video ───────────────────────────────────────────────────────────


def test_evaluate_video_returns_error_on_missing_files():
    """When video captures can't be opened, evaluate returns an error dict."""
    with patch("apps.api.features.ai.service.cv2.VideoCapture") as mock_cap:
        instance = MagicMock()
        instance.isOpened.return_value = False
        mock_cap.return_value = instance

        result = evaluate_video("/missing/orig.mp4", "/missing/sum.mp4")
        assert "error" in result


def test_evaluate_video_success():
    """With mocked captures, verify the evaluation calculation."""
    with patch("apps.api.features.ai.service.cv2.VideoCapture") as mock_cap:
        instance = MagicMock()
        instance.isOpened.return_value = True
        # 300 frames @ 30 FPS = 10 s ; 30 frames @ 30 FPS = 1 s
        instance.get.side_effect = lambda prop: {
            7: 300,   # CAP_PROP_FRAME_COUNT (original)
            5: 30.0,  # CAP_PROP_FPS (original)
        }.get(prop, 0.0)

        mock_summ = MagicMock()
        mock_summ.isOpened.return_value = True
        mock_summ.get.side_effect = lambda prop: {
            7: 30,    # CAP_PROP_FRAME_COUNT (summary)
            5: 30.0,  # CAP_PROP_FPS (summary)
        }.get(prop, 0.0)

        # First call → orig, second call → summ
        mock_cap.side_effect = [instance, mock_summ]

        result = evaluate_video("/videos/orig.mp4", "/videos/sum.mp4")
        assert result["original_duration"] == pytest.approx(10.0)
        assert result["summary_duration"] == pytest.approx(1.0)
        assert result["compression_ratio"] == pytest.approx(0.1)
        assert result["reduction_percentage"] == pytest.approx(90.0)


# ── save_uploaded_video ──────────────────────────────────────────────────────


def test_save_uploaded_video_persists_file():
    payload = b"demo-bytes"

    class DummyFile:
        def __init__(self, data: bytes):
            self._data = data
            self._read = False

        def read(self, *_args, **_kwargs):
            if self._read:
                return b""
            self._read = True
            return self._data

    stored = save_uploaded_video("Demo Video.mp4", file_object=DummyFile(payload))

    assert stored.exists()
    assert stored.suffix == ".mp4"
    assert stored.read_bytes() == payload

    stored.unlink(missing_ok=True)


# ── get_crowd_count_result ───────────────────────────────────────────────────


def test_get_crowd_count_result_missing():
    result = get_crowd_count_result("missing-video")
    assert result["max_count"] == 0
    assert result["crowd_records"] == []


def test_get_crowd_count_result_with_stats(tmp_result_dir, sample_crowd_stats, monkeypatch):
    import apps.api.features.ai.service as svc
    monkeypatch.setattr(svc, "RESULTS_DIR", tmp_result_dir.parent)

    video_dir = tmp_result_dir / "test-video"
    video_dir.mkdir()
    (video_dir / "crowd_count.json").write_text(
        json.dumps(sample_crowd_stats), encoding="utf-8"
    )

    result = get_crowd_count_result("test-video")
    assert result["max_count"] == 12
    assert result["avg_count"] == 5.3
    assert len(result["crowd_records"]) == 3


def test_summarize_video_cleans_old_events(tmp_path, monkeypatch):
    import apps.api.features.ai.service as svc
    results_dir = tmp_path / "results"
    monkeypatch.setattr(svc, "RESULTS_DIR", results_dir)

    # Setup pre-existing events dir with stale clip and events.jsonl
    video_dir = results_dir / "my-video"
    events_dir = video_dir / "events"
    events_dir.mkdir(parents=True)
    stale_clip = events_dir / "event_old.mp4"
    stale_clip.write_bytes(b"stale")
    stale_jsonl = video_dir / "events.jsonl"
    stale_jsonl.write_text("stale line\n", encoding="utf-8")

    # Mock cv2.VideoCapture to simulate video opening and reading 0 frames
    with patch("apps.api.features.ai.service.cv2.VideoCapture") as mock_cap:
        cap_inst = MagicMock()
        cap_inst.isOpened.return_value = True
        cap_inst.get.return_value = 30.0
        cap_inst.read.return_value = (False, None)
        mock_cap.return_value = cap_inst

        video_file = tmp_path / "my-video.mp4"
        video_file.write_bytes(b"dummy")

        result = svc.summarize_video(video_path=video_file)

        # Assert stale clip and stale jsonl were removed
        assert not stale_clip.exists()
        assert (video_dir / "events").exists()
        assert not stale_jsonl.exists()

