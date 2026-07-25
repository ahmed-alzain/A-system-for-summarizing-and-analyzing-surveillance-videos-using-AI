from __future__ import annotations

import logging
import os
import time
from pathlib import Path

import cv2
import numpy as np

from .config import AppConfig
from .detector import MotionResult, SignificantMotionDetector
from .recorder import EventRecorder

LOGGER = logging.getLogger(__name__)


class VideoPipeline:
    def __init__(self, config: AppConfig) -> None:
        self.cfg = config
        self.cfg.output_dir.mkdir(parents=True, exist_ok=True)
        self.detector = SignificantMotionDetector(config.analysis)

    def run(self) -> None:
        os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")
        capture = self._open_capture()
        recorder: EventRecorder | None = None
        frame_index = 0
        last_result: MotionResult | None = None
        debug_writer: cv2.VideoWriter | None = None

        try:
            while True:
                ok, frame = capture.read()
                if not ok or frame is None:
                    if self._is_file_source(self.cfg.source):
                        LOGGER.info("Reached end of input file")
                        break
                    LOGGER.warning("Stream lost; reconnecting")
                    capture.release()
                    time.sleep(self.cfg.runtime.reconnect_seconds)
                    capture = self._open_capture()
                    continue

                if recorder is None:
                    source_fps = float(capture.get(cv2.CAP_PROP_FPS))
                    if not np.isfinite(source_fps) or source_fps < 1:
                        source_fps = self.cfg.recording.default_fps
                    frame_size = (frame.shape[1], frame.shape[0])
                    recorder = EventRecorder(
                        self.cfg.output_dir, frame_size, source_fps, self.cfg.recording
                    )
                    analysis_every = max(1, round(source_fps / self.cfg.analysis.fps))
                    warmup_frames = round(
                        self.cfg.analysis.warmup_seconds * source_fps / analysis_every
                    )
                    LOGGER.info(
                        "Input %dx%d at %.2f FPS; analyzing every %d frame(s)",
                        frame_size[0],
                        frame_size[1],
                        source_fps,
                        analysis_every,
                    )
                    if self.cfg.runtime.save_debug_video:
                        debug_path = self.cfg.output_dir / "debug.mp4"
                        debug_writer = cv2.VideoWriter(
                            str(debug_path),
                            cv2.VideoWriter_fourcc(*"mp4v"),
                            source_fps,
                            frame_size,
                        )

                frame_index += 1
                stream_seconds = frame_index / recorder.fps
                score_for_recorder: float | None = None

                if frame_index % analysis_every == 0:
                    last_result = self.detector.process(frame, warmup_frames=warmup_frames)
                    if last_result.significant:
                        score_for_recorder = last_result.score

                recorder.add_frame(frame, stream_seconds, score_for_recorder)

                if self.cfg.runtime.preview or debug_writer is not None:
                    annotated = self._annotate(frame.copy(), last_result)
                    if debug_writer is not None:
                        debug_writer.write(annotated)
                    if self.cfg.runtime.preview:
                        cv2.imshow("Significant motion", annotated)
                        if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                            break
        finally:
            capture.release()
            if recorder is not None:
                recorder.close()
            if debug_writer is not None:
                debug_writer.release()
            if self.cfg.runtime.preview:
                cv2.destroyAllWindows()

    def _open_capture(self) -> cv2.VideoCapture:
        source: str | int = self.cfg.source
        if source.isdigit() and not Path(source).exists():
            source = int(source)
        while True:
            capture = cv2.VideoCapture(source, cv2.CAP_FFMPEG)
            if capture.isOpened():
                return capture
            capture.release()
            if self._is_file_source(self.cfg.source):
                raise RuntimeError(f"Could not open input file: {self.cfg.source}")
            LOGGER.error("Could not open stream; retrying in %.1fs", self.cfg.runtime.reconnect_seconds)
            time.sleep(self.cfg.runtime.reconnect_seconds)

    @staticmethod
    def _is_file_source(source: str) -> bool:
        return not source.lower().startswith(("rtsp://", "rtsps://", "http://", "https://"))

    @staticmethod
    def _annotate(frame: np.ndarray, result: MotionResult | None) -> np.ndarray:
        if result is None:
            return frame
        scale_x = frame.shape[1] / result.mask.shape[1]
        scale_y = frame.shape[0] / result.mask.shape[0]
        for x, y, w, h in result.boxes:
            p1 = (int(x * scale_x), int(y * scale_y))
            p2 = (int((x + w) * scale_x), int((y + h) * scale_y))
            cv2.rectangle(frame, p1, p2, (255, 255, 255), 2)
        label = (
            f"score={result.score:.2f} significant={int(result.significant)} "
            f"area={result.features.area:.2f} travel={result.features.travel:.2f} "
            f"coherence={result.features.coherence:.2f}"
        )
        cv2.putText(frame, label, (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (255, 255, 255), 2)
        return frame
