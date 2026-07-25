import sys

from apps.api.ai.processing.motion_summary.config import (
    DEFAULT_SUMMARIZATION_CONFIG,
)
from apps.api.app.config import VIDEO_EXTENSIONS, VIDEOS_DIR
from apps.api.features.ai.service import find_videos, summarize_video


CONFIG = DEFAULT_SUMMARIZATION_CONFIG.model_dump()


def main():
    videos = find_videos(VIDEOS_DIR)

    if not videos:
        print(f"No videos found in: {VIDEOS_DIR}")
        print(f"Supported formats: {', '.join(VIDEO_EXTENSIONS)}")
        sys.exit(1)

    print(f"\n{'=' * 60}")
    print("VIDEO SUMMARIZATION SYSTEM")
    print(f"{'=' * 60}")
    print(f"Found {len(videos)} video(s)")
    print(f"Config: {CONFIG}")
    print(f"{'=' * 60}")

    for video_path in videos:
        result = summarize_video(video_path=video_path, config=CONFIG)
        print(f"\nProcessed: {result['video_name']}")
        print(f"Output dir: {result['output_dir']}")
        print(f"Segments: {result['segment_count']}")
        print(f"Timeline: {result['timeline_file']}")
        if result["summary_video"]:
            print(f"Summary: {result['summary_video']}")
        if result["evaluation_file"]:
            print(f"Evaluation: {result['evaluation_file']}")

    print(f"\n{'=' * 60}")
    print("ALL DONE!")
    print(f"{'=' * 60}")
    print(f"Processed {len(videos)} video(s)")


if __name__ == "__main__":
    main()
