"""FFmpeg transcoding — converts generated videos to browser-friendly H.264."""

from __future__ import annotations

import subprocess
from pathlib import Path

from loguru import logger


def transcode_for_web(output_path: str) -> None:
    """Convert the generated video into a browser-friendly H.264 MP4 when possible.

    Uses imageio-ffmpeg (bundled FFmpeg) when available; silently skips
    otherwise so callers never need to guard the call.
    """
    try:
        import imageio_ffmpeg
    except ImportError:
        logger.warning("imageio-ffmpeg not installed, skipping transcoding")
        return

    source = Path(output_path)
    if not source.exists():
        return

    ffmpeg_executable = imageio_ffmpeg.get_ffmpeg_exe()
    temporary_output = source.with_name(f"{source.stem}.websafe{source.suffix}")

    command = [
        ffmpeg_executable,
        "-y",
        "-i",
        str(source),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(temporary_output),
    ]

    try:
        completed = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            text=True,
        )
        if completed.returncode != 0 or not temporary_output.exists():
            logger.error(f"FFmpeg transcoding failed: {completed.stderr}")
            temporary_output.unlink(missing_ok=True)
            return

        temporary_output.replace(source)
        logger.info(f"Successfully transcoded {source} for web playback")
    except OSError as e:
        logger.error(f"FFmpeg process error: {e}")
        temporary_output.unlink(missing_ok=True)
