"""Train HydraNet Head 2 on the sanitized four-class traffic-light subset."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import torch

try:
    from .trainer import HydraNetTrainer
except ImportError:  # Support ``python train.py`` from this directory.
    from trainer import HydraNetTrainer


MODULE_DIR = Path(__file__).resolve().parent
REPO_ROOT = MODULE_DIR.parents[1]
DEFAULT_DATA = MODULE_DIR / "dataset_head2.yaml"
DEFAULT_WEIGHTS = REPO_ROOT / "yolo12s.pt"
DEFAULT_PROJECT = MODULE_DIR / "runs"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--weights", type=Path, default=DEFAULT_WEIGHTS)
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--imgsz", type=int, default=1280)
    parser.add_argument(
        "--batch",
        default="auto",
        help="Global batch integer, or 'auto' (90%% VRAM on one GPU; 16/GPU on DDP)",
    )
    parser.add_argument(
        "--device",
        default="auto",
        help="'auto', 'cpu', a GPU index such as '0', or DDP indices such as '0,1'",
    )
    parser.add_argument("--workers", default="auto", help="Workers per DDP rank, or 'auto'")
    parser.add_argument("--project", type=Path, default=DEFAULT_PROJECT)
    parser.add_argument("--name", default="hydranet_head2_4class_v2")
    parser.add_argument("--patience", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--resume", nargs="?", const=True, default=False)
    parser.add_argument("--exist-ok", action="store_true")
    return parser.parse_args()


def resolve_device(value: str) -> tuple[str, int]:
    if value != "auto":
        if value == "cpu":
            return value, 0
        count = len([item for item in value.split(",") if item.strip()])
        return value, count
    gpu_count = torch.cuda.device_count()
    if gpu_count == 0:
        return "cpu", 0
    return ",".join(str(index) for index in range(gpu_count)), gpu_count


def resolve_batch(value: str, gpu_count: int) -> int | float:
    if value == "auto":
        # Ultralytics AutoBatch accepts a target VRAM fraction only on one GPU.
        if gpu_count == 0:
            return 2
        return 0.90 if gpu_count == 1 else 16 * gpu_count
    try:
        batch = int(value)
    except ValueError as error:
        raise ValueError("--batch must be a positive integer or 'auto'") from error
    if batch < 1:
        raise ValueError("--batch must be positive")
    if gpu_count > 1 and batch % gpu_count:
        raise ValueError(f"Global batch {batch} must be divisible by {gpu_count} GPUs")
    return batch


def resolve_workers(value: str, gpu_count: int) -> int:
    if value != "auto":
        workers = int(value)
        if workers < 0:
            raise ValueError("--workers cannot be negative")
        return workers
    ranks = max(1, gpu_count)
    return max(2, min(8, (os.cpu_count() or 4) // ranks))


def main() -> None:
    args = parse_args()
    data = args.data.expanduser().resolve()
    weights = args.weights.expanduser().resolve()
    if not data.is_file():
        raise FileNotFoundError(
            f"Dataset YAML not found: {data}. Run prepare_dataset.py first."
        )
    if not args.resume and not weights.is_file():
        raise FileNotFoundError(f"YOLO12s weights not found: {weights}")

    device, gpu_count = resolve_device(args.device)
    batch = resolve_batch(args.batch, gpu_count)
    workers = resolve_workers(args.workers, gpu_count)
    if gpu_count > 1:
        print(
            f"DDP enabled: {gpu_count} GPUs, global batch={batch}, "
            f"workers/rank={workers}"
        )
    elif gpu_count == 1:
        print(f"Single GPU: AutoBatch target={batch}, workers={workers}")
    else:
        print(f"CPU mode: batch={batch}, workers=0")

    # DDP's generated temporary script must be able to import this package.
    import_root = REPO_ROOT if __package__ else MODULE_DIR
    current_pythonpath = os.environ.get("PYTHONPATH", "")
    os.environ["PYTHONPATH"] = os.pathsep.join(
        part for part in (str(import_root), current_pythonpath) if part
    )

    overrides = {
        "model": "yolo12s.yaml",  # Architecture is replaced by HydraNetTrainer.
        "pretrained": str(weights),
        "data": str(data),
        "epochs": args.epochs,
        "imgsz": args.imgsz,
        "batch": batch,
        "device": device,
        "workers": workers,
        "project": str(args.project.expanduser().resolve()),
        "name": args.name,
        "exist_ok": args.exist_ok,
        "resume": args.resume,
        "freeze": list(range(5)),
        "amp": True,  # Tesla T4: FP16 Tensor Cores; do not use BF16.
        "channels_last": gpu_count > 0,
        "compile": False,
        "cache": False,
        "optimizer": "AdamW",
        "lr0": 0.001,
        "lrf": 0.01,
        "weight_decay": 0.0005,
        "warmup_epochs": 3.0,
        "cos_lr": True,
        "patience": args.patience,
        "save": True,
        "save_period": 1,  # Spot-instance recovery checkpoint every epoch.
        "val": True,
        "plots": True,
        "seed": args.seed,
        "deterministic": False,
        "cls_remap": False,
        "cls_pw": 0.25,  # Dampened inverse-frequency weighting for rare yellow.
        # Preserve traffic-light colors and avoid overly shrinking tiny lights.
        "hsv_h": 0.005,
        "hsv_s": 0.30,
        "hsv_v": 0.30,
        "scale": 0.25,
        "mosaic": 0.50,
        "close_mosaic": 10,
        "mixup": 0.0,
        "copy_paste": 0.0,
    }
    trainer = HydraNetTrainer(overrides=overrides)
    trainer.train()


if __name__ == "__main__":
    main()
