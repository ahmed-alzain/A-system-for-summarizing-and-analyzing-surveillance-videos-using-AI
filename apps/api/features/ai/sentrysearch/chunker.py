"""Video chunking logic."""

import functools
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

SUPPORTED_VIDEO_EXTENSIONS = (".mp4", ".mov")


def is_supported_video_file(path: str) -> bool:
    """Return True when *path* has a supported video extension."""
    return Path(path).suffix.lower() in SUPPORTED_VIDEO_EXTENSIONS


def _ffmpeg_runs(path: str) -> bool:
    """Return True if *path* can write a trivial output file.

    A simple ``-version`` check is not enough — snap-sandboxed ffmpeg
    exits 0 for ``-version`` but cannot access the real filesystem.
    """
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
            probe_path = tmp.name
        try:
            result = subprocess.run(
                [path, "-y", "-f", "lavfi", "-i", "nullsrc=s=2x2:d=0.1",
                 "-frames:v", "1", probe_path],
                capture_output=True,
                timeout=5,
            )
            return result.returncode == 0 and os.path.getsize(probe_path) > 0
        finally:
            os.unlink(probe_path)
    except Exception:
        return False


@functools.lru_cache(maxsize=1)
def _get_ffmpeg_executable() -> str:
    """Return a usable ffmpeg executable path.

    Search order:
    1. System ffmpeg on PATH (only if it actually runs — e.g. snap
       sandboxed binaries are skipped)
    2. imageio-ffmpeg bundled binary (if installed)
    """
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg and _ffmpeg_runs(system_ffmpeg):
        return system_ffmpeg

    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:  # pragma: no cover - environment specific
        raise RuntimeError(
            "ffmpeg not found on PATH and imageio-ffmpeg is not available. "
            "Install ffmpeg system-wide or `uv add imageio-ffmpeg`."
        ) from exc


def _parse_duration_from_ffmpeg_output(stderr_text: str) -> float:
    """Extract duration from ffmpeg stderr line: Duration: HH:MM:SS.xx"""
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr_text)
    if not match:
        # Surface ffmpeg's own error (e.g. "No such file or directory")
        for line in stderr_text.splitlines():
            lower = line.lower()
            if "no such file" in lower:
                raise FileNotFoundError(f"Video file not found: {line.strip()}")
            if "error" in lower:
                raise RuntimeError(f"ffmpeg error: {line.strip()}")
        raise RuntimeError("Could not determine video duration from ffmpeg output.")

    hours, minutes, seconds = match.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def _get_video_duration(video_path: str) -> float:
    """Get the duration of a video file in seconds.

    Prefer ffprobe when available. Fallback to parsing ffmpeg stderr.
    """
    ffprobe_exe = shutil.which("ffprobe")
    if ffprobe_exe:
        result = subprocess.run(
            [
                ffprobe_exe,
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_format",
                video_path,
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        info = json.loads(result.stdout)
        return float(info["format"]["duration"])

    ffmpeg_exe = _get_ffmpeg_executable()
    result = subprocess.run(
        [ffmpeg_exe, "-i", video_path],
        capture_output=True,
        text=True,
        check=False,
    )
    return _parse_duration_from_ffmpeg_output(result.stderr)


def expected_chunk_spans(
    duration: float,
    chunk_duration: int = 30,
    overlap: int = 5,
) -> list[tuple[float, float]]:
    """Return the (start, end) spans that ``chunk_video`` would produce
    for a video of the given duration, without actually splitting it.

    Used to compute expected chunk IDs for resume/skip logic so we can
    avoid invoking ffmpeg on already-indexed files.
    """
    if overlap >= chunk_duration:
        raise ValueError(
            f"overlap ({overlap}s) must be less than chunk_duration ({chunk_duration}s). "
            "When overlap >= chunk_duration the step between chunks is <= 0, "
            "causing an infinite loop."
        )
    if duration <= chunk_duration:
        return [(0.0, float(duration))]

    step = chunk_duration - overlap
    spans: list[tuple[float, float]] = []
    start = 0.0
    while start < duration:
        end = min(start + chunk_duration, duration)
        spans.append((start, end))
        start += step
        if start + overlap >= duration:
            break
    return spans


def chunk_video(
    video_path: str,
    chunk_duration: int = 30,
    overlap: int = 5,
) -> list[dict]:
    """Split a video into overlapping chunks using ffmpeg.

    Args:
        video_path: Path to the input video file.
        chunk_duration: Duration of each chunk in seconds.
        overlap: Overlap between consecutive chunks in seconds.

    Returns:
        List of dicts with keys: chunk_path, source_file, start_time, end_time.

    Note:
        The caller is responsible for cleaning up the temporary chunk files
        returned in chunk_path.
    """
    video_path = str(Path(video_path).resolve())
    if not os.path.isfile(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")
    ffmpeg_exe = _get_ffmpeg_executable()
    duration = _get_video_duration(video_path)
    spans = expected_chunk_spans(duration, chunk_duration, overlap)
    tmp_dir = tempfile.mkdtemp(prefix="sentrysearch_")
    chunks = []

    for idx, (start, end) in enumerate(spans):
        t = end - start
        chunk_path = os.path.join(tmp_dir, f"chunk_{idx:03d}.mp4")
        subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-ss", str(start),
                "-i", video_path,
                "-t", str(t),
                "-c", "copy",
                chunk_path,
            ],
            capture_output=True,
            check=True,
        )
        chunks.append({
            "chunk_path": chunk_path,
            "source_file": video_path,
            "start_time": start,
            "end_time": end,
        })

    return chunks


def is_still_frame_chunk(
    chunk_path: str,
    threshold: float = 0.98,
    verbose: bool = False,
) -> bool:
    """Fast OpenCV check to detect if a chunk contains mostly static/still scenes."""
    import cv2
    try:
        cap = cv2.VideoCapture(str(chunk_path))
        if not cap.isOpened():
            return False
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total < 5:
            cap.release()
            return False

        indices = [total // 5, total // 2, 4 * total // 5]
        target_set = set(indices)
        max_idx = max(indices)
        frames = []
        curr_frame = 0

        while cap.isOpened() and curr_frame <= max_idx:
            ret, frame = cap.read()
            if not ret or frame is None:
                break
            if curr_frame in target_set:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                small = cv2.resize(gray, (64, 64))
                frames.append(small)
            curr_frame += 1

        cap.release()

        if len(frames) < 3:
            return False

        diff1 = float(cv2.absdiff(frames[0], frames[1]).mean())
        diff2 = float(cv2.absdiff(frames[1], frames[2]).mean())

        # If average pixel change between frames is negligible (< 1.2), scene is still
        return diff1 < 1.2 and diff2 < 1.2

    except Exception:
        return False


def preprocess_chunk(
    chunk_path: str,
    target_resolution: int = 480,
    target_fps: int = 5,
) -> str:
    """Downscale and reduce frame rate of a video chunk for cheaper embedding.

    Args:
        chunk_path: Path to the input video chunk.
        target_resolution: Target height in pixels (width scales to maintain aspect ratio).
        target_fps: Target frames per second.

    Returns:
        Path to the preprocessed file, or the original chunk_path on failure.
    """
    try:
        ffmpeg_exe = _get_ffmpeg_executable()
        base, ext = os.path.splitext(chunk_path)
        out_path = f"{base}_preprocessed{ext}"

        subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-i", chunk_path,
                "-vf", f"scale=-2:{target_resolution},fps={target_fps}",
                "-c:v", "libx264",
                "-crf", "28",
                "-c:a", "aac",
                "-b:a", "64k",
                out_path,
            ],
            capture_output=True,
            check=True,
        )
        return out_path
    except Exception:
        return chunk_path


def scan_directory(directory_path: str) -> list[str]:
    """Recursively find supported video files in a directory.

    Args:
        directory_path: Root directory to scan.

    Returns:
        Sorted list of absolute file paths.
    """
    video_files = []
    for root, _dirs, files in os.walk(directory_path):
        for f in files:
            if is_supported_video_file(f):
                video_files.append(os.path.join(root, f))
    video_files.sort()
    return video_files
