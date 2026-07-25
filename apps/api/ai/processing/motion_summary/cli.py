from __future__ import annotations

import argparse
import logging
from pathlib import Path

from .config import load_config
from .pipeline import VideoPipeline
from .summarizer import build_summary


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="motion-summary",
        description="Real-time significant-motion summarizer for CCTV streams",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    monitor = sub.add_parser("monitor", help="Monitor a video file or RTSP stream")
    monitor.add_argument("--config", default="config.yaml", help="YAML configuration path")
    monitor.add_argument("--source", help="Override the source from the YAML file")
    monitor.add_argument("--preview", action="store_true", help="Show a tuning preview window")

    summarize = sub.add_parser("summarize", help="Concatenate event clips into one video")
    summarize.add_argument("--events", default="./output/events", help="Directory of MP4 clips")
    summarize.add_argument("--output", default="./output/summary.mp4", help="Output MP4 path")
    summarize.add_argument("--ffmpeg", default="ffmpeg", help="FFmpeg executable")
    return parser


def main() -> None:
    args = _parser().parse_args()
    if args.command == "monitor":
        config = load_config(args.config)
        if args.source:
            config.source = args.source
        if args.preview:
            config.runtime.preview = True
        logging.basicConfig(
            level=getattr(logging, config.runtime.log_level.upper(), logging.INFO),
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        )
        VideoPipeline(config).run()
    elif args.command == "summarize":
        output = build_summary(Path(args.events), Path(args.output), args.ffmpeg)
        print(output)


if __name__ == "__main__":
    main()
