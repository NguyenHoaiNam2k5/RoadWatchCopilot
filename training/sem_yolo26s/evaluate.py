"""Đánh giá model semantic: mIoU tổng + IoU TỪNG CLASS.

mIoU tổng che giấu vấn đề thật: `lane_marking` chỉ chiếm 2.43% pixel, còn
`background` chiếm 82%. Một model bỏ qua hoàn toàn vạch kẻ vẫn có pixel accuracy
rất cao. Bảng per-class mới là thứ cần đọc.

    python3.14 evaluate.py --weights weights/BEST_sem_bdd4_ep13.pt
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parent
REPO_ROOT = MODULE_DIR.parents[1]
DEFAULT_DATA = REPO_ROOT / "data/RoadWatch_Dataset/sem_bdd4/dataset.yaml"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--device", default="0")
    p.add_argument("--split", default="val")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    from ultralytics import YOLO

    model = YOLO(str(args.weights))
    m = model.val(task="semantic", data=str(args.data), imgsz=args.imgsz,
                  batch=args.batch, device=args.device, split=args.split,
                  plots=True, verbose=False)

    names = model.names if isinstance(model.names, dict) else dict(enumerate(model.names))
    rd = m.results_dict if hasattr(m, "results_dict") else {}

    print(f"\n{'='*66}\nTỔNG THỂ ({args.split})")
    for k, v in rd.items():
        if isinstance(v, (int, float)):
            print(f"  {k:<28}{v:.4f}")

    # IoU từng class: tên thuộc tính khác nhau giữa các bản Ultralytics.
    per_class = None
    for attr in ("iou", "ious", "class_iou", "per_class_iou"):
        val = getattr(m, attr, None)
        if val is not None:
            per_class = val
            break
    if per_class is None and hasattr(m, "confusion_matrix"):
        import numpy as np

        cm = np.asarray(m.confusion_matrix.matrix, dtype=np.float64)
        n = min(cm.shape[0], len(names))
        cm = cm[:n, :n]
        inter = np.diag(cm)
        union = cm.sum(0) + cm.sum(1) - inter
        per_class = inter / np.maximum(union, 1e-9)

    rows = []
    if per_class is not None:
        vals = [float(v) for v in per_class]
        print(f"\n{'='*66}\nIoU TỪNG CLASS (xếp từ TỆ NHẤT lên)")
        print(f"  {'class':<26}{'IoU':>10}")
        rows = sorted(({"class": names.get(i, str(i)), "iou": v}
                       for i, v in enumerate(vals) if i in names),
                      key=lambda r: r["iou"])
        for r in rows:
            flag = "  <-- yếu" if r["iou"] < 0.5 else ""
            print(f"  {r['class']:<26}{r['iou']:>10.4f}{flag}")
        weak = [r["class"] for r in rows if r["iou"] < 0.5]
        if weak:
            print(f"\n⚠️  {len(weak)} class có IoU < 0.5: {', '.join(weak)}")
    else:
        print("\n(Không lấy được IoU per-class từ đối tượng metrics)")

    out = args.weights.parent.parent / f"eval_{args.split}.json"
    out.write_text(json.dumps({
        "weights": str(args.weights), "split": args.split, "imgsz": args.imgsz,
        "overall": {k: float(v) for k, v in rd.items() if isinstance(v, (int, float))},
        "per_class": rows,
    }, indent=2, ensure_ascii=False))
    print(f"\n-> {out}")


if __name__ == "__main__":
    main()
