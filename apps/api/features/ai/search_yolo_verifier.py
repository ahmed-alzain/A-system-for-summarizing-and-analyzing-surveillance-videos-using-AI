from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import cv2
from loguru import logger

from apps.api.app.torch_runtime import (
    cuda_autocast_context,
    inference_context,
    resolve_torch_device_by_name,
    warmup_cuda_device,
)
from apps.api.ai.processing.crowd_counter.detector import TrackerArgs
from yolox.data.data_augment import preproc
from yolox.exp import get_exp
from yolox.tracker.byte_tracker import BYTETracker
from yolox.utils import postprocess


PERSON_QUERY_KEYWORDS = {
    "person", "people", "man", "woman", "human", "pedestrian", "worker",
    "someone", "somebody", "individual", "guy", "girl", "boy", "personnel",
}

_YOLO_VERIFIER = None


@dataclass
class YoloVerificationScore:
    detected_people: int
    unique_tracks: int
    moving_tracks: int
    confidence: float


def query_needs_person_verification(query: str) -> bool:
    tokens = {token.strip(".,!?").lower() for token in query.split()}
    return bool(tokens & PERSON_QUERY_KEYWORDS)


class SearchYoloVerifier:
    """Isolated YOLOX + ByteTrack verification for search results.

    This module is intentionally separate from crowd counting so search can
    reuse the same detector/tracker without changing the crowd-count pipeline.
    """

    def __init__(
        self,
        exp_file: str = "apps/api/exps/example/mot/yolox_m_mix_det.py",
        ckpt_path: str = "pretrained/bytetrack_m_mot17.pth.tar",
        conf_threshold: float = 0.3,
        nms_threshold: float = 0.45,
        track_threshold: float = 0.5,
        track_buffer: int = 30,
        match_threshold: float = 0.8,
        min_box_area: float = 10.0,
        target_gpu_name: str = "NVIDIA GeForce RTX 2050",
        use_mixed_precision: bool = True,
        frame_stride: int = 5,
        max_frames: int = 24,
    ) -> None:
        self.exp_file = exp_file
        self.ckpt_path = ckpt_path
        self.conf_threshold = conf_threshold
        self.nms_threshold = nms_threshold
        self.track_threshold = track_threshold
        self.track_buffer = track_buffer
        self.match_threshold = match_threshold
        self.min_box_area = min_box_area
        self.target_gpu_name = target_gpu_name
        self.use_mixed_precision = use_mixed_precision
        self.frame_stride = frame_stride
        self.max_frames = max_frames
        self._loaded = False
        self._torch = None
        self._model = None
        self._exp = None
        self._dev = None
        self._using_cuda = False
        self._test_size = None
        self._rgb_means = (0.485, 0.456, 0.406)
        self._std = (0.229, 0.224, 0.225)

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        import torch

        ckpt = Path(self.ckpt_path)
        if not ckpt.exists():
            raise FileNotFoundError(f"YOLOX checkpoint not found: {self.ckpt_path}")

        exp = get_exp(self.exp_file, None)
        exp.test_conf = self.conf_threshold
        exp.nmsthre = self.nms_threshold
        model = exp.get_model()

        dev, using_cuda = resolve_torch_device_by_name(
            torch,
            target_device_name=self.target_gpu_name,
            cuda_memory_fraction=None,
        )
        model.to(dev)
        model.eval()
        warmup_cuda_device(torch, dev)

        logger.info("Loading search-verifier YOLOX weights from {}", self.ckpt_path)
        state = torch.load(self.ckpt_path, map_location=dev)
        model.load_state_dict(state["model"])

        self._torch = torch
        self._model = model
        self._exp = exp
        self._dev = dev
        self._using_cuda = using_cuda
        self._test_size = exp.test_size
        self._loaded = True

    def score_candidate(
        self,
        source_file: str,
        start_time: float,
        end_time: float,
    ) -> YoloVerificationScore:
        self._ensure_loaded()
        assert self._torch is not None
        assert self._model is not None
        assert self._exp is not None
        assert self._dev is not None
        assert self._test_size is not None

        cap = cv2.VideoCapture(str(source_file))
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open video file for verification: {source_file}")

        fps = float(cap.get(cv2.CAP_PROP_FPS)) or 30.0
        start_frame = max(0, int(start_time * fps))
        end_frame = max(start_frame, int(end_time * fps))
        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

        tracker_args = TrackerArgs(
            track_thresh=self.track_threshold,
            track_buffer=self.track_buffer,
            match_thresh=self.match_threshold,
            min_box_area=self.min_box_area,
        )
        tracker = BYTETracker(tracker_args, frame_rate=fps)

        frame_no = start_frame
        sampled = 0
        max_people = 0
        unique_tracks: set[int] = set()
        moving_tracks: set[int] = set()
        last_centers: dict[int, tuple[float, float]] = {}

        while frame_no <= end_frame and sampled < self.max_frames:
            ret, frame = cap.read()
            if not ret or frame is None:
                break

            current_frame = frame_no
            frame_no += 1
            if (current_frame - start_frame) % self.frame_stride != 0:
                continue

            height, width = frame.shape[:2]
            img, _ratio = preproc(frame, self._test_size, self._rgb_means, self._std)
            img = self._torch.from_numpy(img).unsqueeze(0).float().to(self._dev)

            with inference_context(self._torch):
                with cuda_autocast_context(
                    self._torch,
                    self._using_cuda,
                    enabled=self.use_mixed_precision,
                ):
                    outputs = self._model(img)
                    outputs = postprocess(
                        outputs,
                        self._exp.num_classes,
                        self._exp.test_conf,
                        self._exp.nmsthre,
                    )

            online_targets: list = []
            if outputs[0] is not None:
                online_targets = tracker.update(outputs[0], [height, width], self._test_size)

            frame_people = 0
            for t in online_targets:
                tlwh = t.tlwh
                tid = t.track_id
                vertical = tlwh[2] / max(tlwh[3], 1e-6) > tracker_args.aspect_ratio_thresh
                if tlwh[2] * tlwh[3] <= tracker_args.min_box_area or vertical:
                    continue
                frame_people += 1
                unique_tracks.add(tid)
                center = (float(tlwh[0] + tlwh[2] / 2.0), float(tlwh[1] + tlwh[3] / 2.0))
                prev = last_centers.get(tid)
                if prev is not None:
                    if math.dist(prev, center) >= 12.0:
                        moving_tracks.add(tid)
                last_centers[tid] = center

            max_people = max(max_people, frame_people)
            sampled += 1

        cap.release()
        confidence = min(
            1.0,
            (0.45 if max_people > 0 else 0.0)
            + min(0.25, 0.1 * len(unique_tracks))
            + min(0.30, 0.12 * len(moving_tracks)),
        )
        return YoloVerificationScore(
            detected_people=max_people,
            unique_tracks=len(unique_tracks),
            moving_tracks=len(moving_tracks),
            confidence=round(confidence, 4),
        )


def get_search_yolo_verifier() -> SearchYoloVerifier:
    global _YOLO_VERIFIER
    if _YOLO_VERIFIER is None:
        _YOLO_VERIFIER = SearchYoloVerifier()
    return _YOLO_VERIFIER
