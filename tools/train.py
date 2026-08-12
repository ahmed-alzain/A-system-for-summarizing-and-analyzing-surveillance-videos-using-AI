#!/usr/bin/env python3
"""Minimal YOLOX training entrypoint for this project."""

from __future__ import annotations

import argparse
from types import SimpleNamespace

from apps.api.exps.default.yolox_s import Exp
from apps.api.yolox.core.trainer import Trainer


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Train YOLOX-S for this project.")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--fp16", action="store_true")
    parser.add_argument("--occupy", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--ckpt", type=str, default=None)
    parser.add_argument("--start-epoch", type=int, default=None)
    parser.add_argument("--experiment-name", type=str, default="yolox_s_custom_train")
    parser.add_argument("--local-rank", type=int, default=0)
    return parser


def main() -> None:
    args = build_parser().parse_args()

    exp = Exp()
    exp.max_epoch = 140
    exp.input_size = (640, 640)
    exp.test_size = (640, 640)
    exp.basic_lr_per_img = 0.01 / 64.0
    exp.momentum = 0.9

    trainer_args = SimpleNamespace(
        batch_size=args.batch_size,
        fp16=args.fp16,
        occupy=args.occupy,
        resume=args.resume,
        ckpt=args.ckpt,
        start_epoch=args.start_epoch,
        experiment_name=args.experiment_name,
        local_rank=args.local_rank,
    )

    trainer = Trainer(exp, trainer_args)
    trainer.train()


if __name__ == "__main__":
    main()
