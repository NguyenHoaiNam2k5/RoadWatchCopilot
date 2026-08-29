"""Chạy model biển báo lên ảnh, thư mục ảnh, hoặc video — kèm đo latency.

Đo latency GPU thuần (có cuda.synchronize, warmup) tách riêng khỏi FPS pipeline,
vì chỉ chỉ số đầu mới quy đổi được sang ngân sách khung hình của Jetson.

    python3.14 predict.py --weights runs/signs/weights/best.pt \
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


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument("--source", type=Path, required=True, help="ảnh, thư mục, hoặc video")
    p.add_argument("--imgsz", type=int, default=1280)
    p.add_argument("--conf", type=float, default=0.25)
    p.add_argument("--frames", type=int, default=900, help="chỉ áp dụng cho video")
    p.add_argument("--start-frame", type=int, default=0)
    p.add_argument("--device", default="0")
    p.add_argument("--outdir", type=Path, default=MODULE_DIR / "outputs")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    from ultralytics import YOLO

    args.outdir.mkdir(parents=True, exist_ok=True)
    model = YOLO(str(args.weights))
    names = model.names if isinstance(model.names, dict) else dict(enumerate(model.names))
    kw = {"imgsz": args.imgsz, "conf": args.conf, "device": args.device,
          "quantize": 16, "verbose": False}

    is_video = args.source.suffix.lower() in {".mp4", ".avi", ".mov", ".mkv"}
    stem = args.source.stem

    if not is_video:
        results = model.predict(str(args.source), **kw)
        counts: dict[str, int] = {}
        for r in results:
            Path(args.outdir / f"{stem}_{Path(r.path).stem}.jpg").write_bytes(
                cv2.imencode(".jpg", r.plot())[1].tobytes())
            for c in (r.boxes.cls.tolist() if r.boxes is not None else []):
                counts[names[int(c)]] = counts.get(names[int(c)], 0) + 1
        print(json.dumps(counts, indent=2, ensure_ascii=False))
        print(f"-> {args.outdir}")
        return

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

    writer = cv2.VideoWriter(str(args.outdir / f"{stem}_signs.mp4"),
                             cv2.VideoWriter_fourcc(*"mp4v"), fps, (OUT_WIDTH, out_h))
    lat: list[float] = []
    counts: dict[str, int] = {}
    frames_hit = 0
    t_start = time.perf_counter()
    n = 0
    with open(args.outdir / f"{stem}_signs.jsonl", "w") as jl:
        while n < args.frames:
            ok, frame = cap.read()
            if not ok:
                break
            torch.cuda.synchronize()
            t0 = time.perf_counter()
            r = model.predict(frame, **kw)[0]
            torch.cuda.synchronize()
            lat.append((time.perf_counter() - t0) * 1000)

            dets = []
            if r.boxes is not None and len(r.boxes):
                frames_hit += 1
                for b, c, cf in zip(r.boxes.xyxy.tolist(), r.boxes.cls.tolist(),
                                    r.boxes.conf.tolist()):
                    label = names[int(c)]
                    counts[label] = counts.get(label, 0) + 1
                    dets.append({"class": label, "conf": round(cf, 4),
                                 "bbox": [round(v, 1) for v in b]})
            jl.write(json.dumps({"frame": args.start_frame + n, "detections": dets}) + "\n")
            writer.write(cv2.resize(r.plot(), (OUT_WIDTH, out_h)))
            n += 1
    elapsed = time.perf_counter() - t_start
    cap.release()
    writer.release()

    report = {
        "weights": str(args.weights), "source": str(args.source),
        "imgsz": args.imgsz, "conf": args.conf, "frames": n,
        "latency": {
            "gpu_mean_ms": round(float(np.mean(lat)), 2),
            "gpu_p50_ms": round(float(np.percentile(lat, 50)), 2),
            "gpu_p95_ms": round(float(np.percentile(lat, 95)), 2),
            "theoretical_fps": round(1000 / float(np.mean(lat)), 1),
            "pipeline_fps": round(n / elapsed, 2),
        },
        "frames_with_detections": frames_hit,
        "detections_by_class": dict(sorted(counts.items(), key=lambda kv: -kv[1])),
    }
    (args.outdir / f"{stem}_signs_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False))
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
