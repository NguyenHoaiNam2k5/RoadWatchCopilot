"""Benchmark one YOLO model against a video: latency stats + annotated output.

Measures pure GPU inference latency separately from pipeline FPS, because only
the former maps onto the Jetson frame budget. Decode/annotate/encode costs are
an artifact of this desktop harness and would not exist on the edge device.

Usage:
    python3.14 bench.py --model weights/yolo26s.pt --task detect --frames 900
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import cv2
import numpy as np
import torch
from ultralytics import YOLO


MODULE_DIR = Path(__file__).resolve().parent
DEFAULT_VIDEO = Path("/home/t9/code/P-162/data/test/test_video3.mp4")
WARMUP_FRAMES = 10
OUT_WIDTH = 1280  # Annotated preview is downscaled; 1080p output is 15x larger.


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--task", required=True, choices=["detect", "semantic", "depth"])
    parser.add_argument("--video", type=Path, default=DEFAULT_VIDEO)
    parser.add_argument("--frames", type=int, default=900)
    # Traffic lights in test_video3 live almost entirely in frames 900-1800;
    # a window starting at 0 measures latency fine but sees no lights at all.
    parser.add_argument("--start-frame", type=int, default=900)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--half", action="store_true", default=True)
    parser.add_argument("--name", default=None)
    parser.add_argument("--outdir", type=Path, default=MODULE_DIR / "outputs")
    return parser.parse_args()


def summarize_detect(result, names: dict) -> dict:
    boxes = result.boxes
    if boxes is None or len(boxes) == 0:
        return {"n": 0, "classes": {}}
    counts: dict[str, int] = {}
    for cls_id in boxes.cls.tolist():
        label = names[int(cls_id)]
        counts[label] = counts.get(label, 0) + 1
    return {"n": len(boxes), "classes": counts}


def summarize_semantic(result, names: dict) -> dict:
    mask = result.semantic_mask
    if mask is None:
        return {"n": 0, "classes": {}}
    arr = mask.data.cpu().numpy() if hasattr(mask.data, "cpu") else np.asarray(mask.data)
    arr = arr.squeeze()
    total = arr.size
    ids, counts = np.unique(arr, return_counts=True)
    # Report pixel share per class; only classes above 0.5% to keep the log small.
    shares = {
        names.get(int(i), str(int(i))): round(float(c) / total * 100, 2)
        for i, c in zip(ids, counts)
        if c / total > 0.005
    }
    return {"n": int(len(ids)), "classes": shares}


def summarize_depth(result, names: dict) -> dict:
    depth = result.depth
    if depth is None:
        return {"n": 0, "classes": {}}
    arr = depth.data.cpu().numpy() if hasattr(depth.data, "cpu") else np.asarray(depth.data)
    arr = arr.squeeze()
    h, w = arr.shape[-2:]
    # Ego-lane probe: the road strip directly ahead of the car.
    probe = arr[int(h * 0.75) : int(h * 0.95), int(w * 0.4) : int(w * 0.6)]
    return {
        "n": int(arr.size),
        "min_m": round(float(np.nanmin(arr)), 2),
        "max_m": round(float(np.nanmax(arr)), 2),
        "mean_m": round(float(np.nanmean(arr)), 2),
        "ego_lane_mean_m": round(float(np.nanmean(probe)), 2),
    }


SUMMARIZERS = {
    "detect": summarize_detect,
    "semantic": summarize_semantic,
    "depth": summarize_depth,
}


def percentile(values: list[float], q: float) -> float:
    return round(float(np.percentile(values, q)), 2)


def main() -> None:
    args = parse_args()
    model_path = args.model if args.model.is_absolute() else MODULE_DIR / args.model
    if not model_path.is_file():
        raise FileNotFoundError(f"Weights not found: {model_path}")

    name = args.name or model_path.stem
    args.outdir.mkdir(parents=True, exist_ok=True)
    video_out = args.outdir / f"{name}_annotated.mp4"
    jsonl_out = args.outdir / f"{name}_results.jsonl"
    report_out = args.outdir / f"{name}_report.json"

    capture = cv2.VideoCapture(str(args.video))
    if not capture.isOpened():
        raise RuntimeError(f"Cannot open video: {args.video}")
    src_fps = capture.get(cv2.CAP_PROP_FPS) or 30.0
    src_w = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    src_h = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    src_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    out_h = int(OUT_WIDTH * src_h / src_w)

    model = YOLO(str(model_path))
    names = model.names if isinstance(model.names, dict) else dict(enumerate(model.names))
    summarize = SUMMARIZERS[args.task]

    predict_kwargs = {
        "imgsz": args.imgsz,
        "device": 0,
        "quantize": 16 if args.half else 32,  # 'half' is deprecated in 8.4.
        "verbose": False,
    }
    if args.task == "detect":
        predict_kwargs["conf"] = args.conf

    # Warm up CUDA kernels and cuDNN autotune so the first frames do not skew p95.
    ok, frame = capture.read()
    if not ok:
        raise RuntimeError("Empty video")
    for _ in range(WARMUP_FRAMES):
        model.predict(frame, **predict_kwargs)
    torch.cuda.synchronize()
    capture.set(cv2.CAP_PROP_POS_FRAMES, args.start_frame)

    writer = cv2.VideoWriter(
        str(video_out), cv2.VideoWriter_fourcc(*"mp4v"), src_fps, (OUT_WIDTH, out_h)
    )

    infer_ms: list[float] = []
    ul_infer_ms: list[float] = []
    frames_with_content = 0
    class_totals: dict[str, float] = {}
    depth_samples: list[float] = []

    pipeline_start = time.perf_counter()
    processed = 0
    with open(jsonl_out, "w") as jsonl:
        while processed < args.frames:
            ok, frame = capture.read()
            if not ok:
                break

            torch.cuda.synchronize()
            t0 = time.perf_counter()
            result = model.predict(frame, **predict_kwargs)[0]
            torch.cuda.synchronize()
            infer_ms.append((time.perf_counter() - t0) * 1000)
            ul_infer_ms.append(float(result.speed.get("inference", 0.0)))

            summary = summarize(result, names)
            if summary.get("n", 0) > 0:
                frames_with_content += 1
            for label, value in summary.get("classes", {}).items():
                class_totals[label] = class_totals.get(label, 0) + value
            if args.task == "depth":
                depth_samples.append(summary["ego_lane_mean_m"])

            jsonl.write(json.dumps({"frame": args.start_frame + processed, **summary}) + "\n")
            writer.write(cv2.resize(result.plot(), (OUT_WIDTH, out_h)))
            processed += 1

    pipeline_seconds = time.perf_counter() - pipeline_start
    capture.release()
    writer.release()

    report = {
        "model": {
            "file": str(model_path),
            "name": name,
            "task": args.task,
            "params_m": round(sum(p.numel() for p in model.model.parameters()) / 1e6, 2),
            "class_count": len(names),
        },
        "config": {
            "imgsz": args.imgsz,
            "precision": "fp16" if args.half else "fp32",
            "device": torch.cuda.get_device_name(0),
            "conf": args.conf if args.task == "detect" else None,
        },
        "source_video": {
            "file": str(args.video),
            "width": src_w,
            "height": src_h,
            "fps": round(src_fps, 2),
            "total_frames": src_frames,
        },
        "latency": {
            "frames": processed,
            "start_frame": args.start_frame,
            "gpu_infer_mean_ms": round(float(np.mean(infer_ms)), 2),
            "gpu_infer_p50_ms": percentile(infer_ms, 50),
            "gpu_infer_p95_ms": percentile(infer_ms, 95),
            "gpu_infer_max_ms": round(float(np.max(infer_ms)), 2),
            "theoretical_fps": round(1000 / float(np.mean(infer_ms)), 1),
            "ultralytics_infer_mean_ms": round(float(np.mean(ul_infer_ms)), 2),
            "pipeline_seconds": round(pipeline_seconds, 2),
            "pipeline_fps": round(processed / pipeline_seconds, 2),
        },
        "content": {
            "frames_with_content": frames_with_content,
            "class_totals": {
                k: (round(v / processed, 2) if args.task == "semantic" else int(v))
                for k, v in sorted(class_totals.items(), key=lambda kv: -kv[1])
            },
        },
        "outputs": {"video": str(video_out), "jsonl": str(jsonl_out)},
    }
    if args.task == "semantic":
        report["content"]["note"] = "class_totals = mean percent of pixels per frame"
    if depth_samples:
        report["content"]["ego_lane_depth_m"] = {
            "mean": round(float(np.mean(depth_samples)), 2),
            "p05": percentile(depth_samples, 5),
            "p95": percentile(depth_samples, 95),
        }

    report_out.write_text(json.dumps(report, indent=2))
    print(json.dumps(report["latency"], indent=2))
    print(f"\nreport -> {report_out}")


if __name__ == "__main__":
    main()
