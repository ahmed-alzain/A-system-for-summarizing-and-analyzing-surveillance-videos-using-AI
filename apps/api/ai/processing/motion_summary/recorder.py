from __future__ import annotations

import json
import logging
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

from .config import RecordingConfig

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class EncodedFrame:
    jpeg: bytes
    stream_seconds: float


class EventRecorder:
    """Maintains a compressed pre-event ring and writes completed event clips."""

    def __init__(
        self,
        output_dir: Path,
        frame_size: tuple[int, int],
        fps: float,
        config: RecordingConfig,
    ) -> None:
        self.output_dir = output_dir
        self.events_dir = output_dir / "events"
        self.events_dir.mkdir(parents=True, exist_ok=True)
        self.metadata_path = output_dir / "events.jsonl"
        self.frame_size = frame_size
        self.fps = fps
        self.cfg = config
        self.pre_frames = max(1, round(config.pre_seconds * fps))
        self.post_frames = max(1, round(config.post_seconds * fps))
        self.min_frames = max(1, round(config.min_event_seconds * fps))
        self.max_frames = max(1, round(config.max_event_seconds * fps))
        self.ring: deque[EncodedFrame] = deque(maxlen=self.pre_frames)
        self.active: list[EncodedFrame] | None = None
        self.last_motion_index = -1
        self.frame_index = 0
        self.event_peak_score = 0.0
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="event-writer")
        self.pending: list[Future[Path | None]] = []

    def add_frame(self, frame: np.ndarray, stream_seconds: float, score: float | None) -> None:
        packet = self._encode(frame, stream_seconds)
        if packet is None:
            # Encoding failed — skip this frame
            return
        self.frame_index += 1

        if self.active is None:
            self.ring.append(packet)
            if score is not None:
                self.active = list(self.ring)
                self.last_motion_index = self.frame_index
                self.event_peak_score = score
                LOGGER.info("Event started at %.2fs", stream_seconds)
            return

        self.active.append(packet)
        if score is not None:
            self.last_motion_index = self.frame_index
            self.event_peak_score = max(self.event_peak_score, score)

        reached_quiet_end = self.frame_index - self.last_motion_index >= self.post_frames
        reached_maximum = len(self.active) >= self.max_frames
        if reached_quiet_end or reached_maximum:
            self._finish_event(forced=reached_maximum)

    def close(self) -> list[Path]:
        try:
            if self.active:
                self._finish_event(forced=True)
            completed: list[Path] = []
            for future in self.pending:
                try:
                    path = future.result()
                    if path is not None:
                        completed.append(path)
                except Exception:
                    LOGGER.exception("Error getting result from event writer thread")
            self.executor.shutdown(wait=True)
            LOGGER.info("Event recording closed: %d events saved", len(completed))
            return completed
        except Exception:
            LOGGER.exception("Error closing event recorder")
            return [f.result() for f in self.pending if f.done() and f.result() is not None]

    def _finish_event(self, forced: bool) -> None:
        assert self.active is not None
        frames = self.active
        peak_score = self.event_peak_score
        self.active = None
        self.event_peak_score = 0.0
        self.ring.clear()

        if len(frames) < self.min_frames:
            LOGGER.info("Discarded short event (%d frames) at %.2fs",
                         len(frames), frames[0].stream_seconds)
            return
        try:
            future = self.executor.submit(self._write_event, frames, peak_score, forced)
            self.pending.append(future)
        except Exception:
            LOGGER.exception("Failed to submit event write task")
        # Avoid retaining completed Future objects forever on long-running services.
        self.pending = [item for item in self.pending if not item.done()] + [
            item for item in self.pending if item.done() and item.exception() is not None
        ]

    def _encode(self, frame: np.ndarray, stream_seconds: float) -> EncodedFrame | None:
        try:
            ok, encoded = cv2.imencode(
                ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self.cfg.jpeg_quality]
            )
            if not ok:
                raise RuntimeError("Could not JPEG-encode a frame for the ring buffer")
            return EncodedFrame(encoded.tobytes(), stream_seconds)
        except Exception:
            LOGGER.exception("Failed to encode frame at %.2fs", stream_seconds)
            return None

    def _write_event(
        self, frames: list[EncodedFrame], peak_score: float, forced: bool
    ) -> Path | None:
        try:
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
            output_path = self.events_dir / f"event_{timestamp}.mp4"
            fourcc = cv2.VideoWriter_fourcc(*self.cfg.codec)
            writer = cv2.VideoWriter(str(output_path), fourcc, self.fps, self.frame_size)
            if not writer.isOpened():
                LOGGER.error("Could not open VideoWriter for %s", output_path)
                return None

            written = 0
            try:
                for packet in frames:
                    try:
                        array = np.frombuffer(packet.jpeg, dtype=np.uint8)
                        frame = cv2.imdecode(array, cv2.IMREAD_COLOR)
                        if frame is None:
                            LOGGER.warning("Failed to decode frame at %.2fs", packet.stream_seconds)
                            continue
                        if (frame.shape[1], frame.shape[0]) != self.frame_size:
                            frame = cv2.resize(frame, self.frame_size)
                        writer.write(frame)
                        written += 1
                    except Exception:
                        LOGGER.exception("Error writing frame at %.2fs", packet.stream_seconds)
                        continue
            finally:
                writer.release()

            if written == 0:
                output_path.unlink(missing_ok=True)
                LOGGER.warning("Event with 0 written frames deleted: %s", output_path)
                return None

            metadata = {
                "file": str(output_path),
                "created_utc": datetime.now(timezone.utc).isoformat(),
                "stream_start_seconds": frames[0].stream_seconds,
                "stream_end_seconds": frames[-1].stream_seconds,
                "duration_seconds": written / self.fps,
                "peak_motion_score": round(peak_score, 4),
                "forced_end": forced,
            }
            try:
                with self.metadata_path.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(metadata, ensure_ascii=False) + "\n")
            except Exception:
                LOGGER.exception("Failed to write metadata for event at %.2fs", frames[0].stream_seconds)

            LOGGER.info("Saved event %s (%.1fs, %d frames)", output_path, metadata["duration_seconds"], written)
            return output_path

        except Exception:
            LOGGER.exception("Failed to write event to %s", self.events_dir)
            return None
