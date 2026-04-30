import shutil
import uuid
from pathlib import Path

from apps.api.features.ai.service import find_videos, get_video_result, save_uploaded_video


def test_find_videos_returns_supported_files():
    tmp_path = Path("data/cache") / f"test-videos-{uuid.uuid4().hex}"
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "sample.mp4").write_bytes(b"")
    (tmp_path / "ignore.txt").write_text("x", encoding="utf-8")

    videos = find_videos(tmp_path)

    assert len(videos) == 1
    assert videos[0].endswith("sample.mp4")
    shutil.rmtree(tmp_path)


def test_get_video_result_handles_missing_result():
    result = get_video_result("missing-video")

    assert result["timeline"] == []
    assert result["summary_video"] is None
    assert result["evaluation"] is None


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
