"""Chạy model semantic lên video — phủ vùng màu + đo latency.

Đo latency GPU thuần (có cuda.synchronize, warmup) tách khỏi FPS pipeline, vì
chỉ chỉ số đầu mới quy đổi được sang ngân sách khung hình của Jetson.

    python3.14 predict.py --weights weights/BEST_sem_bdd4_ep13.pt \
        --source ../../data/test/test_video3.mp4 --frames 900
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import cv2
import numpy as np
import torch

MODULE_DIR = Path(__file__).resolve().parent
OUT_WIDTH = 1280
WARMUP = 10
# BGR. background để trong suốt.
COLORS = {1: (0, 255, 0), 2: (255, 100, 0), 3: (0, 0, 255)}
LEGEND = [("lan dang di", (0, 255, 0)), ("lan khac", (255, 100, 0)),
          ("vach ke duong", (0, 0, 255))]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--frames", type=int, default=900)
    p.add_argument("--start-frame", type=int, default=0)
    p.add_argument("--device", default="0")
    p.add_argument("--alpha", type=float, default=0.45)
    p.add_argument("--outdir", type=Path, default=MODULE_DIR / "outputs")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    from ultralytics import YOLO

    args.outdir.mkdir(parents=True, exist_ok=True)
    model = YOLO(str(args.weights))
    names = model.names if isinstance(model.names, dict) else dict(enumerate(model.names))
    kw = {"task": "semantic", "imgsz": args.imgsz, "device": args.device, "verbose": False}

    cap = cv2.VideoCapture(str(args.source))
    if not cap.isOpened():
        raise RuntimeError(f"Không mở được video: {args.source}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    out_h = int(OUT_WIDTH * h / w)

    ok, frame = cap.read()
    if not ok:
        raise RuntimeError("Video rỗng")
    for _ in range(WARMUP):
        model.predict(frame, **kw)
    torch.cuda.synchronize()
    cap.set(cv2.CAP_PROP_POS_FRAMES, args.start_frame)

    stem = args.source.stem
    writer = cv2.VideoWriter(str(args.outdir / f"{stem}_sem.mp4"),
                             cv2.VideoWriter_fourcc(*"mp4v"), fps, (OUT_WIDTH, out_h))
    lat: list[float] = []
    px_sum = np.zeros(len(names), dtype=np.float64)
    n = 0
    t_start = time.perf_counter()
    with open(args.outdir / f"{stem}_sem.jsonl", "w") as jl:
        while n < args.frames:
            ok, frame = cap.read()
            if not ok:
                break
            torch.cuda.synchronize()
            t0 = time.perf_counter()
            r = model.predict(frame, **kw)[0]
            torch.cuda.synchronize()
            lat.append((time.perf_counter() - t0) * 1000)

            m = r.semantic_mask.data
            m = m.cpu().numpy() if hasattr(m, "cpu") else np.asarray(m)
            m = cv2.resize(np.squeeze(m).astype(np.uint8), (w, h),
                           interpolation=cv2.INTER_NEAREST)

            overlay = np.zeros_like(frame)
            for k, c in COLORS.items():
                overlay[m == k] = c
            blended = cv2.addWeighted(frame, 1 - args.alpha, overlay, args.alpha, 0)
            # Vạch kẻ vẽ đặc: quá mảnh, pha mờ sẽ không nhìn thấy.
            blended[m == 3] = (0, 0, 255)
            for i, (txt, col) in enumerate(LEGEND):
                y = 30 + i * 32
                cv2.rectangle(blended, (12, y - 16), (36, y + 6), col, -1)
                cv2.putText(blended, txt, (46, y), cv2.FONT_HERSHEY_SIMPLEX,
                            0.7, (255, 255, 255), 2)

            share = {}
            vals, counts = np.unique(m, return_counts=True)
            for v, c in zip(vals.tolist(), counts.tolist()):
                if v < len(px_sum):
                    px_sum[v] += c
                    share[names.get(v, str(v))] = round(c / m.size * 100, 2)
            jl.write(json.dumps({"frame": args.start_frame + n, "pixel_pct": share}) + "\n")
            writer.write(cv2.resize(blended, (OUT_WIDTH, out_h)))
            n += 1
    elapsed = time.perf_counter() - t_start
    cap.release()
    writer.release()

    total = px_sum.sum()
    report = {
        "weights": str(args.weights), "source": str(args.source),
        "imgsz": args.imgsz, "frames": n,
        "latency": {
            "gpu_mean_ms": round(float(np.mean(lat)), 2),
            "gpu_p50_ms": round(float(np.percentile(lat, 50)), 2),
            "gpu_p95_ms": round(float(np.percentile(lat, 95)), 2),
            "theoretical_fps": round(1000 / float(np.mean(lat)), 1),
            "pipeline_fps": round(n / elapsed, 2),
        },
        "mean_pixel_pct": {names.get(i, str(i)): round(px_sum[i] / total * 100, 2)
                           for i in range(len(px_sum))},
    }
    (args.outdir / f"{stem}_sem_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False))
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
