"""Đánh giá model detection (xe/người/đèn): mAP tổng thể + bảng chi tiết TỪNG class.

mAP tổng thể che giấu vấn đề: dataset mất cân bằng 22:1 (car : tl_yellow) nên một model bỏ sót
hoàn toàn các class hiếm vẫn có thể đạt mAP tổng cao. Bảng per-class là thứ
thực sự cần đọc.

    python3.14 evaluate.py --weights runs/signs/weights/best.pt
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parent
REPO_ROOT = MODULE_DIR.parents[1]
DEFAULT_DATA = REPO_ROOT / "data/RoadWatch_Dataset/detection_bdd7/dataset.yaml"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--imgsz", type=int, default=960)
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--device", default="0")
    # Máy local (python3.14) chết với workers>0: dataloader forkserver ném
    # ConnectionResetError. Trên EC2 (python3.10) thì workers>0 chạy bình thường.
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--split", default="val")
    p.add_argument("--json-out", type=Path, default=None)
    return p.parse_args()


def main() -> None:
    args = parse_args()
    from ultralytics import YOLO

    model = YOLO(str(args.weights))
    m = model.val(
        data=str(args.data), imgsz=args.imgsz, batch=args.batch, workers=args.workers,
        device=args.device, split=args.split, plots=True, verbose=False,
    )

    names = model.names if isinstance(model.names, dict) else dict(enumerate(model.names))
    box = m.box

    print(f"\n{'='*74}\nTỔNG THỂ  ({args.split})")
    print(f"  mAP50     {box.map50:.4f}")
    print(f"  mAP50-95  {box.map:.4f}")
    print(f"  precision {box.mp:.4f}      recall {box.mr:.4f}")

    # ap_class_index cho biết class nào thực sự có mặt trong split này.
    rows = []
    for i, c in enumerate(box.ap_class_index):
        rows.append({
            "class": names[int(c)],
            "precision": float(box.p[i]), "recall": float(box.r[i]),
            "map50": float(box.ap50[i]), "map50_95": float(box.ap[i]),
        })
    rows.sort(key=lambda r: r["map50"])

    print(f"\n{'='*74}\nTỪNG CLASS (xếp từ TỆ NHẤT lên — đọc mấy dòng đầu trước)")
    print(f"  {'class':<24}{'P':>8}{'R':>8}{'mAP50':>9}{'mAP50-95':>10}")
    for r in rows:
        flag = "  <-- yếu" if r["map50"] < 0.5 else ""
        print(f"  {r['class']:<24}{r['precision']:>8.3f}{r['recall']:>8.3f}"
              f"{r['map50']:>9.3f}{r['map50_95']:>10.3f}{flag}")

    weak = [r["class"] for r in rows if r["map50"] < 0.5]
    missing = [names[i] for i in names if i not in set(int(c) for c in box.ap_class_index)]
    if weak:
        print(f"\n⚠️  {len(weak)} class có mAP50 < 0.5: {', '.join(weak)}")
    if missing:
        print(f"⚠️  Không xuất hiện trong split '{args.split}': {', '.join(missing)}")

    out = args.json_out or args.weights.parent.parent / f"eval_{args.split}.json"
    out.write_text(json.dumps({
        "weights": str(args.weights), "split": args.split, "imgsz": args.imgsz,
        "overall": {"map50": float(box.map50), "map50_95": float(box.map),
                    "precision": float(box.mp), "recall": float(box.mr)},
        "per_class": rows, "weak_classes": weak, "missing_in_split": missing,
    }, indent=2, ensure_ascii=False))
    print(f"\n-> {out}")


if __name__ == "__main__":
    main()
