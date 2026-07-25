"""YOLOX detection helpers — model loading, preprocessing, and tracker arguments."""

from __future__ import annotations


class TrackerArgs:
    """Simple namespace for BYTETracker configuration parameters."""

    def __init__(
        self,
        track_thresh: float = 0.5,
        track_buffer: int = 30,
        match_thresh: float = 0.8,
        aspect_ratio_thresh: float = 1.6,
        min_box_area: float = 10,
        mot20: bool = False,
    ) -> None:
        self.track_thresh = track_thresh
        self.track_buffer = track_buffer
        self.match_thresh = match_thresh
        self.aspect_ratio_thresh = aspect_ratio_thresh
        self.min_box_area = min_box_area
        self.mot20 = mot20
