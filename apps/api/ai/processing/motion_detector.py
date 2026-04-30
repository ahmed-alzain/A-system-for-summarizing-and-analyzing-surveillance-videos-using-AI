import json
import os
import subprocess
from pathlib import Path

import cv2
import numpy as np


class MotionDetector:
    """High-quality motion detection using MOG2."""

    def __init__(self, history=500, var_threshold=16, detect_shadows=True):
        self.bg = cv2.createBackgroundSubtractorMOG2(
            history=history,
            varThreshold=var_threshold,
            detectShadows=detect_shadows,
        )
        self.kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

    def process_frame(self, frame):
        """Process a frame and return motion information."""
        fg_mask = self.bg.apply(frame)
        _, fg_mask = cv2.threshold(fg_mask, 250, 255, cv2.THRESH_BINARY)
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, self.kernel)
        changed = np.count_nonzero(fg_mask)
        percent = (changed / fg_mask.size) * 100

        return {"mask": fg_mask, "percent": percent, "pixels": changed}


def detect_motion_improved(
    video_path,
    min_duration_sec=2.0,
    merge_gap_sec=5.0,
    pre_event_sec=2.0,
    post_event_sec=4.0,
    min_motion_percent=0.05,
    min_segment_frames=15,
):
    """Improved motion detection with better event preservation."""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Cannot open: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    detector = MotionDetector(history=500, var_threshold=16)
    min_frames = max(min_segment_frames, int(min_duration_sec * fps))
    merge_gap = int(merge_gap_sec * fps)
    pre_buffer = int(pre_event_sec * fps)
    post_buffer = int(post_event_sec * fps)

    raw_motion = []

    for frame_idx in range(total_frames):
        ret, frame = cap.read()
        if not ret:
            break

        result = detector.process_frame(frame)
        raw_motion.append(result["percent"])

        if frame_idx % 5000 == 0 and frame_idx != 0:
            print(f"Processed {frame_idx}/{total_frames} frames")

    cap.release()

    if not raw_motion:
        return {"segments": [], "total_frames": 0}

    raw_array = np.array(raw_motion)
    valid_motion = raw_array[raw_array >= min_motion_percent * 0.5]
    thresh = max(np.percentile(valid_motion, 20), min_motion_percent) if len(valid_motion) > 0 else min_motion_percent

    motion_frames = []
    for i, percent in enumerate(raw_motion):
        if percent >= thresh:
            motion_frames.append(
                {
                    "frame": i,
                    "time": round(i / fps, 3),
                    "percent": round(percent, 2),
                }
            )

    if not motion_frames:
        return {"segments": [], "total_frames": total_frames, "fps": fps}

    segments = []
    seg_start = motion_frames[0]["frame"]
    seg_end = motion_frames[0]["frame"]

    for i in range(1, len(motion_frames)):
        gap = motion_frames[i]["frame"] - motion_frames[i - 1]["frame"]

        if gap <= merge_gap:
            seg_end = motion_frames[i]["frame"]
        else:
            if seg_end - seg_start + 1 >= min_frames:
                seg_start_exp = max(0, seg_start - pre_buffer)
                seg_end_exp = min(total_frames - 1, seg_end + post_buffer)
                duration = seg_end - seg_start + 1
                duration_sec = duration / fps
                segments.append(
                    {
                        "start_frame": int(seg_start),
                        "end_frame": int(seg_end),
                        "start_time": round(seg_start / fps, 3),
                        "end_time": round(seg_end / fps, 3),
                        "duration": round(duration_sec, 2),
                        "start_expanded": int(seg_start_exp),
                        "end_expanded": int(seg_end_exp),
                        "start_time_expanded": round(seg_start_exp / fps, 3),
                        "end_time_expanded": round(seg_end_exp / fps, 3),
                    }
                )

            seg_start = motion_frames[i]["frame"]
            seg_end = motion_frames[i]["frame"]

    if seg_end - seg_start + 1 >= min_frames:
        seg_start_exp = max(0, seg_start - pre_buffer)
        seg_end_exp = min(total_frames - 1, seg_end + post_buffer)
        duration = seg_end - seg_start + 1
        duration_sec = duration / fps
        segments.append(
            {
                "start_frame": int(seg_start),
                "end_frame": int(seg_end),
                "start_time": round(seg_start / fps, 3),
                "end_time": round(seg_end / fps, 3),
                "duration": round(duration_sec, 2),
                "start_expanded": int(seg_start_exp),
                "end_expanded": int(seg_end_exp),
                "start_time_expanded": round(seg_start_exp / fps, 3),
                "end_time_expanded": round(seg_end_exp / fps, 3),
            }
        )

    segments = merge_fragmented_segments(
        segments,
        merge_gap,
        total_frames,
        fps,
        pre_buffer,
        post_buffer,
    )

    return {
        "video_name": os.path.splitext(os.path.basename(video_path))[0],
        "total_frames": total_frames,
        "fps": fps,
        "width": width,
        "height": height,
        "motion_frame_count": len(motion_frames),
        "segments": segments,
    }


def merge_fragmented_segments(segments, merge_gap, total_frames, fps, pre_buffer, post_buffer):
    if not segments:
        return []

    merged = [segments[0]]

    for seg in segments[1:]:
        gap = seg["start_frame"] - merged[-1]["end_frame"]
        if gap <= merge_gap:
            merged[-1]["end_frame"] = seg["end_frame"]
            merged[-1]["end_time"] = seg["end_time"]
            merged[-1]["duration"] = round(
                (merged[-1]["end_frame"] - merged[-1]["start_frame"] + 1) / fps,
                2,
            )
            merged[-1]["end_expanded"] = seg["end_expanded"]
            merged[-1]["end_time_expanded"] = seg["end_time_expanded"]
        else:
            merged.append(seg)

    min_duration_frames = int(2.0 * fps)
    final = []
    for seg in merged:
        duration = seg["end_frame"] - seg["start_frame"] + 1
        if duration >= min_duration_frames:
            final.append(seg)

    for seg in final:
        duration = seg["end_frame"] - seg["start_frame"] + 1
        seg["start_expanded"] = max(0, seg["start_frame"] - pre_buffer)
        seg["end_expanded"] = min(total_frames - 1, seg["end_frame"] + post_buffer)
        seg["start_time_expanded"] = round(seg["start_expanded"] / fps, 3)
        seg["end_time_expanded"] = round(seg["end_expanded"] / fps, 3)
        seg["duration"] = round(duration / fps, 2)

    return final


def detect_motion(video_path, **kwargs):
    return detect_motion_improved(
        video_path,
        min_duration_sec=kwargs.get("min_duration_sec", 2.0),
        merge_gap_sec=kwargs.get("merge_gap_sec", 4.0),
        pre_event_sec=kwargs.get("pre_event_sec", 2.0),
        post_event_sec=kwargs.get("post_event_sec", 3.0),
        min_motion_percent=kwargs.get("min_motion_percent", 0.08),
        min_segment_frames=kwargs.get("min_segment_frames", 15),
    )


def extract_segments(video_path, segments, output_path):
    if not segments:
        return False

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return False

    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(output_path, fourcc, fps, (width, height))

    for seg in segments:
        start = seg["start_expanded"]
        end = seg["end_expanded"]
        cap.set(cv2.CAP_PROP_POS_FRAMES, start)

        for _ in range(start, end + 1):
            ret, frame = cap.read()
            if not ret:
                break
            writer.write(frame)

    writer.release()
    cap.release()
    if not os.path.exists(output_path):
        return False

    _transcode_for_web(output_path)
    return os.path.exists(output_path)


def _transcode_for_web(output_path: str) -> None:
    """Convert the generated video into a browser-friendly H.264 MP4 when possible."""
    try:
        import imageio_ffmpeg
    except ImportError:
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
            temporary_output.unlink(missing_ok=True)
            return

        temporary_output.replace(source)
    except OSError:
        temporary_output.unlink(missing_ok=True)


def summarize_video(input_path, output_dir=None, config=None):
    if config is None:
        config = {
            "min_duration_sec": 2.0,
            "merge_gap_sec": 4.0,
            "pre_event_sec": 2.0,
            "post_event_sec": 3.0,
            "min_motion_percent": 0.08,
        }

    if output_dir is None:
        video_name = os.path.splitext(os.path.basename(input_path))[0]
        output_dir = os.path.join("results", video_name)

    os.makedirs(output_dir, exist_ok=True)

    result = detect_motion_improved(
        video_path=input_path,
        min_duration_sec=config["min_duration_sec"],
        merge_gap_sec=config["merge_gap_sec"],
        pre_event_sec=config["pre_event_sec"],
        post_event_sec=config["post_event_sec"],
        min_motion_percent=config["min_motion_percent"],
    )

    output_video = os.path.join(output_dir, "summary.mp4")

    if result["segments"]:
        extract_segments(input_path, result["segments"], output_video)

    segments_simple = []
    for seg in result.get("segments", []):
        segments_simple.append(
            {
                "start_time": seg["start_time_expanded"],
                "end_time": seg["end_time_expanded"],
                "duration": round(seg["end_time_expanded"] - seg["start_time_expanded"], 2),
            }
        )

    timeline_file = os.path.join(output_dir, "timeline.json")
    with open(timeline_file, "w", encoding="utf-8") as file:
        json.dump(segments_simple, file, indent=2)

    return result
