"""Chạy test_video3 qua ĐÚNG bộ model mà web_demo đang dùng và xuất khung đã vẽ.

Không tự dựng lại pipeline: script nạp PerceptionEngine với cùng
configs/runtime.json, nên bộ model, ngưỡng và độ phân giải đều là của runtime.

    /usr/bin/python3.14 training/landing_v2/tools/render_webdemo_frames.py \
        --frames 40 --stride 90 --start 1500 --out <thư mục>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "web_demo" / "backend"))

from roadwatch.config import ConfigManager  # noqa: E402
from roadwatch.perception import PerceptionEngine  # noqa: E402

# Cùng bảng màu với landing: xanh = đã bám, đỏ = nguy hiểm/vạch kẻ
C_BOX = (232, 122, 45)      # BGR ~ signal blue
C_LANE = (60, 60, 235)      # BGR ~ alert red
C_DRIVE = (232, 122, 45)


def overlay(frame: np.ndarray, objs, signs, lane) -> np.ndarray:
    out = frame.copy()
    drive = lane.get("drivable_mask")
    lanem = lane.get("lane_mask")
    if drive is not None and drive.any():
        tint = np.zeros_like(out)
        tint[drive > 0] = C_DRIVE
        out = cv2.addWeighted(out, 1.0, tint, 0.28, 0)
    if lanem is not None and lanem.any():
        tint = np.zeros_like(out)
        tint[lanem > 0] = C_LANE
        out = cv2.addWeighted(out, 1.0, tint, 0.75, 0)
    h, w = out.shape[:2]
    for det in list(objs) + list(signs):
        box = det.get("bbox") or det.get("box")
        if not box:
            continue
        x1, y1, x2, y2 = box
        if max(x1, y1, x2, y2) <= 1.5:  # toạ độ chuẩn hoá
            x1, x2 = x1 * w, x2 * w
            y1, y2 = y1 * h, y2 * h
        cv2.rectangle(out, (int(x1), int(y1)), (int(x2), int(y2)), C_BOX, 2)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=str(ROOT / "web_demo" / "media" / "test_video3.mp4"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", type=int, default=40)
    ap.add_argument("--stride", type=int, default=90)
    ap.add_argument("--start", type=int, default=0)
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    cfg = ConfigManager()
    engine = PerceptionEngine(cfg.snapshot() if hasattr(cfg, "snapshot") else cfg._config)
    engine.warmup()
    print(json.dumps(engine.status(), ensure_ascii=False, indent=1))

    cap = cv2.VideoCapture(args.source)
    if not cap.isOpened():
        raise SystemExit(f"Không mở được {args.source}")

    index = args.start
    rows = []
    for i in range(args.frames):
        cap.set(cv2.CAP_PROP_POS_FRAMES, index)
        ok, frame = cap.read()
        if not ok:
            break
        objs, t_obj = engine.objects.infer(frame)
        sgns, t_sgn = engine.signs.infer(frame)
        lane, t_lane = engine.lane.infer(frame)
        img = overlay(frame, objs, sgns, lane)
        name = f"f{index:06d}.jpg"
        cv2.imwrite(str(out_dir / name), img, [cv2.IMWRITE_JPEG_QUALITY, 92])
        rows.append({
            "file": name, "frame": index,
            "objects": len(objs), "signs": len(sgns),
            "lane_quality": lane.get("quality", 0.0),
            "lane_pixels": lane.get("lane_pixels", 0),
            "ms": {"objects": round(t_obj, 1), "signs": round(t_sgn, 1), "lane": round(t_lane, 1)},
        })
        print(f"{name}  obj={len(objs):2d} sign={len(sgns)} q={lane.get('quality'):.3f} "
              f"({t_obj:.0f}/{t_sgn:.0f}/{t_lane:.0f} ms)")
        index += args.stride
    cap.release()
    (out_dir / "index.json").write_text(
        json.dumps({"source": args.source, "status": engine.status(), "frames": rows},
                   ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
