import os
import sys
import json
import glob as g

from core.motion_detector import detect_motion, extract_segments
from core.evaluator import evaluate_summarization


VIDEO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Videos")

CONFIG = {
    "min_duration_sec": 2.0,
    "merge_gap_sec": 5.0,
    "pre_event_sec": 2.0,
    "post_event_sec": 4.0,
    "min_motion_percent": 0.05
}

VIDEO_EXTENSIONS = [".mp4", ".avi", ".mov", ".mkv"]


def find_videos(directory):
    """Find all video files in the directory."""
    videos = []
    for ext in VIDEO_EXTENSIONS:
        pattern = os.path.join(directory, f"*{ext}")
        videos.extend(g.glob(pattern))
    
    videos = sorted(set(videos))
    return videos


def process_video(video_path, config):
    """Process a single video file."""
    video_name = os.path.splitext(os.path.basename(video_path))[0]
    
    print(f"\n{'='*60}")
    print(f"Processing: {video_name}")
    print(f"{'='*60}")
    
    result = detect_motion(
        video_path=video_path,
        min_duration_sec=config["min_duration_sec"],
        merge_gap_sec=config["merge_gap_sec"],
        pre_event_sec=config["pre_event_sec"],
        post_event_sec=config["post_event_sec"],
        min_motion_percent=config["min_motion_percent"]
    )
    
    output_dir = os.path.join("results", video_name)
    os.makedirs(output_dir, exist_ok=True)
    
    output_video = os.path.join(output_dir, "summary.mp4")
    
    if result["segments"]:
        print(f"\nExtracting to: {output_video}")
        extract_segments(video_path, result["segments"], output_video)
        print(f"Created: {output_video}")
    
    timeline_file = os.path.join(output_dir, "timeline.json")
    segments_output = [
        {
            "start_time": seg["start_time_expanded"],
            "end_time": seg["end_time_expanded"],
            "duration": round(seg["end_time_expanded"] - seg["start_time_expanded"], 2)
        }
        for seg in result.get("segments", [])
    ]
    
    with open(timeline_file, "w") as f:
        json.dump(segments_output, f, indent=2)
    
    print(f"Timeline: {timeline_file}")
    
    print(f"\n{'='*60}")
    print("RESULTS")
    print(f"{'='*60}")
    print(f"Total frames: {result['total_frames']}")
    print(f"Motion frames: {result.get('motion_frame_count', 0)}")
    print(f"Segments: {len(result['segments'])}")
    
    total_duration = sum(
        seg["end_time_expanded"] - seg["start_time_expanded"]
        for seg in result.get("segments", [])
    )
    print(f"Summary duration: {total_duration:.1f}s")
    print(f"{'='*60}")
    
    print(f"\nRunning evaluation...")
    evaluation_path = os.path.join(output_dir, "evaluation.json")
    eval_report = evaluate_summarization(video_path, output_video, evaluation_path)
    
    return result


def main():
    videos = find_videos(VIDEO_DIR)
    
    if not videos:
        print(f"No videos found in: {VIDEO_DIR}")
        print(f"Supported formats: {', '.join(VIDEO_EXTENSIONS)}")
        sys.exit(1)
    
    print(f"\n{'='*60}")
    print("VIDEO SUMMARIZATION SYSTEM")
    print(f"{'='*60}")
    print(f"Found {len(videos)} video(s)")
    print(f"Config: {CONFIG}")
    print(f"{'='*60}")
    
    results = []
    
    for video_path in videos:
        result = process_video(video_path, CONFIG)
        results.append(result)
    
    print(f"\n{'='*60}")
    print("ALL DONE!")
    print(f"{'='*60}")
    print(f"Processed {len(results)} video(s)")


if __name__ == "__main__":
    main()