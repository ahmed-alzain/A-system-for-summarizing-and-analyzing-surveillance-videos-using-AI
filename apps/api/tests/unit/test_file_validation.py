from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from apps.api.app.file_validation import (
    validate_video_path,
    validate_video_upload,
)


class TestValidateVideoUpload:
    """Tests for upload file validation."""

    def test_valid_mp4_passes(self):
        mock_file = MagicMock()
        mock_file.filename = "video.mp4"
        mock_file.content_type = "video/mp4"
        validate_video_upload(mock_file)  # Should not raise

    def test_valid_avi_passes(self):
        mock_file = MagicMock()
        mock_file.filename = "video.avi"
        mock_file.content_type = "video/x-msvideo"
        validate_video_upload(mock_file)  # Should not raise

    def test_valid_mov_passes(self):
        mock_file = MagicMock()
        mock_file.filename = "video.mov"
        mock_file.content_type = "video/quicktime"
        validate_video_upload(mock_file)  # Should not raise

    def test_valid_mkv_passes(self):
        mock_file = MagicMock()
        mock_file.filename = "video.mkv"
        mock_file.content_type = "video/x-matroska"
        validate_video_upload(mock_file)  # Should not raise

    def test_invalid_extension_raises_400(self):
        mock_file = MagicMock()
        mock_file.filename = "document.pdf"
        mock_file.content_type = "application/pdf"
        with pytest.raises(HTTPException) as exc:
            validate_video_upload(mock_file)
        assert exc.value.status_code == 400

    def test_no_filename_skips_extension_check(self):
        mock_file = MagicMock()
        mock_file.filename = None
        mock_file.content_type = "video/mp4"
        validate_video_upload(mock_file)  # Should not raise

    def test_unknown_content_type_warns_but_does_not_block(self):
        mock_file = MagicMock()
        mock_file.filename = "video.mp4"
        mock_file.content_type = "application/octet-stream"
        validate_video_upload(mock_file)  # Should not raise


class TestValidateVideoPath:
    """Tests for path-based video validation."""

    def test_valid_video_file_passes(self):
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
            f.write(b"dummy video content")
            temp_path = f.name

        try:
            result = validate_video_path(temp_path)
            assert result.exists()
            assert result.suffix == ".mp4"
        finally:
            Path(temp_path).unlink(missing_ok=True)

    def test_missing_file_raises_404(self):
        with pytest.raises(HTTPException) as exc:
            validate_video_path("/nonexistent/video.mp4")
        assert exc.value.status_code == 404

    def test_invalid_extension_raises_400(self):
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            f.write(b"not a video")
            temp_path = f.name

        try:
            with pytest.raises(HTTPException) as exc:
                validate_video_path(temp_path)
            assert exc.value.status_code == 400
        finally:
            Path(temp_path).unlink(missing_ok=True)
