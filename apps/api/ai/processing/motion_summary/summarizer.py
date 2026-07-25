from __future__ import annotations

import logging
import shutil
import subprocess
import tempfile
from pathlib import Path

LOGGER = logging.getLogger(__name__)


def build_summary(events_dir: Path, output_path: Path, ffmpeg: str = "ffmpeg") -> Path:
    """Concatenate event clips into a single summary video via FFmpeg."""
    try:
        if shutil.which(ffmpeg) is None:
            raise RuntimeError("FFmpeg was not found in PATH")

        clips = sorted(
            path.resolve() for path in events_dir.glob("*.mp4") if path.is_file()
        )
        if not clips:
            raise RuntimeError(f"No MP4 event clips found in {events_dir}")

        LOGGER.info(
            "build_summary: concatenating %d clips from %s", len(clips), events_dir,
        )

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False) as handle:
            list_path = Path(handle.name)
            for clip in clips:
                escaped = str(clip).replace("'", "'\\''")
                handle.write(f"file '{escaped}'\n")

        command = [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "warning",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(list_path),
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            str(output_path),
        ]
        try:
            subprocess.run(command, check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as exc:
            LOGGER.error(
                "FFmpeg failed (exit %d): stdout=%s stderr=%s",
                exc.returncode, exc.stdout[-500:] if exc.stdout else "",
                exc.stderr[-500:] if exc.stderr else "",
            )
            raise RuntimeError(f"FFmpeg failed with exit code {exc.returncode}") from exc
        finally:
            list_path.unlink(missing_ok=True)

        size_mb = output_path.stat().st_size / (1024 * 1024)
        LOGGER.info(
            "build_summary complete: %s (%.1f MB)", output_path.name, size_mb,
        )
        return output_path

    except RuntimeError:
        raise  # re-raise known errors
    except Exception:
        LOGGER.exception("Unexpected error in build_summary for %s", events_dir)
        raise
