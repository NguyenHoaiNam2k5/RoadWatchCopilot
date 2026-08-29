"""Chuẩn hoá BDD100k sang YOLO 7 class + lấy mẫu theo chất lượng.

Vì sao KHÔNG lấy ngẫu nhiên
---------------------------
BDD100k mất cân bằng cực nặng: `car` 714,121 box nhưng `motor` chỉ 3,002 (238:1).
Lấy ngẫu nhiên 10% còn ~300 box xe máy — vô dụng, mà xe máy lại là phương tiện
chủ đạo ở Việt Nam.

Ngược lại `car` có mặt ở 98.9% số ảnh. Nên **chọn ảnh theo class hiếm thì class
phổ biến tự có đủ** — đó là nguyên tắc của script này.

Cách chấm điểm
--------------
Mỗi ảnh được chấm bằng tổng trọng số hiếm của các box trong đó, cộng thưởng cho
mật độ nhãn, trừ điểm cho box bị che/cắt và box quá nhỏ. Sắp giảm dần rồi lấy N
ảnh đầu. Không chia tầng cứng — ảnh chứa class hiếm tự nổi lên đầu.

    python3 prepare_bdd100k_det.py --train-size 7000 --val-size 2000
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import os
from pathlib import Path

RAW = Path("/home/t9/code/P-162/data/raw")
LABELS = RAW / "bdd100k_labels/100k"
IMAGES = RAW / "bdd100k_images_100k/images"
OUT = Path("/home/t9/code/P-162/data/RoadWatch_Dataset/detection_bdd7")

IMG_W, IMG_H = 1280, 720

# Gộp 7 class — xem training/LAYER1_MODEL_PLAN.md mục 3 để biết lý do từng nhóm.
MERGE = {
    "person": "person", "rider": "person",          # rider LÀ người; box xe đã riêng
    "motor": "two_wheeler", "bike": "two_wheeler",  # dữ liệu quá thưa để tách
    "car": "car",
    "truck": "large_vehicle", "bus": "large_vehicle", "train": "large_vehicle",
    # KHÔNG có "traffic sign": model sign_traffic_yolo26s đã làm việc đó với
    # mAP50 0.9436. Để lại đây sẽ (a) tiêu 17.9% tín hiệu train cho việc thừa,
    # (b) nếu dùng làm cò kích hoạt thì recall của detector thành trần cứng cho
    # cả nhánh biển báo — thêm điểm hỏng nối tiếp. Biển vẫn nằm trong ảnh nhưng
    # không có nhãn, tức được học như background — đúng ý đồ, và còn giúp giảm
    # nhầm biển thành đèn giao thông.
}
CLASSES = ["person", "two_wheeler", "car", "large_vehicle",
           "tl_red", "tl_yellow", "tl_green"]
CLS_ID = {c: i for i, c in enumerate(CLASSES)}

# Trọng số hiếm: nghịch đảo căn bậc hai tần suất, chuẩn hoá thủ công cho dễ đọc.
# tl_yellow (3,423 box) và two_wheeler (10,229) là hai nút thắt thật sự.
RARITY = {
    "tl_yellow": 3.0, "two_wheeler": 1.5, "large_vehicle": 0.5,
    "person": 0.3, "tl_red": 0.15, "tl_green": 0.1, "car": 0.02,
}
MIN_BOX_PX = 8      # box nhỏ hơn là nhiễu nhãn
MAX_DENSITY = 40    # trần thưởng mật độ, tránh ưu ái ảnh kẹt xe cực đông


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--train-size", type=int, default=7000, help="10%% của 70,000")
    p.add_argument("--val-size", type=int, default=2000)
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument("--copy", action="store_true",
                   help="Copy ảnh thật thay vì symlink (dùng khi cần zip đẩy lên S3)")
    return p.parse_args()


def read_one(json_path: Path) -> tuple[list[tuple[int, float, float, float, float]], dict] | None:
    """Trả về (danh sách box YOLO, thống kê chất lượng) hoặc None nếu ảnh vô dụng."""
    try:
        data = json.loads(json_path.read_text())
    except Exception:
        return None

    objects = data.get("frames", [{}])[0].get("objects", [])
    boxes: list[tuple[int, float, float, float, float]] = []
    per_class: collections.Counter = collections.Counter()
    n_bad_flag = n_tiny = 0

    for obj in objects:
        box = obj.get("box2d")
        if not box:
            continue
        category = obj.get("category")
        attrs = obj.get("attributes", {})

        if category == "traffic light":
            color = attrs.get("trafficLightColor", "none")
            if color == "none":
                continue  # 57,225 box, nhìn giống hệt 3 màu kia -> loại hẳn
            name = f"tl_{color}"
        else:
            name = MERGE.get(category)
        if name not in CLS_ID:
            continue

        # Clip về trong khung ảnh trước khi chuẩn hoá.
        x1 = max(0.0, min(box["x1"], IMG_W))
        y1 = max(0.0, min(box["y1"], IMG_H))
        x2 = max(0.0, min(box["x2"], IMG_W))
        y2 = max(0.0, min(box["y2"], IMG_H))
        w, h = x2 - x1, y2 - y1
        if w <= 0 or h <= 0:
            continue
        if w < MIN_BOX_PX or h < MIN_BOX_PX:
            n_tiny += 1
            continue
        if attrs.get("occluded") or attrs.get("truncated"):
            n_bad_flag += 1

        boxes.append((CLS_ID[name], (x1 + x2) / 2 / IMG_W, (y1 + y2) / 2 / IMG_H,
                      w / IMG_W, h / IMG_H))
        per_class[name] += 1

    if not boxes:
        return None
    return boxes, {
        "per_class": per_class,
        "n": len(boxes),
        "frac_bad": n_bad_flag / len(boxes),
        "frac_tiny": n_tiny / (len(boxes) + n_tiny),
        "attrs": data.get("attributes", {}),
    }


def score(stat: dict) -> float:
    """Điểm chất lượng: hiếm là chính, mật độ là phụ, che/cắt và box nhỏ bị trừ."""
    s = sum(RARITY[c] * n for c, n in stat["per_class"].items())
    s += 0.2 * math.log1p(min(stat["n"], MAX_DENSITY))
    s -= 0.5 * stat["frac_bad"]
    s -= 1.0 * stat["frac_tiny"]
    return s


def build_split(split: str, size: int, out: Path, copy: bool) -> dict:
    files = sorted((LABELS / split).glob("*.json"))
    print(f"[{split}] đọc {len(files)} nhãn ...")

    scored = []
    for i, f in enumerate(files, 1):
        parsed = read_one(f)
        if parsed is None:
            continue
        boxes, stat = parsed
        scored.append((score(stat), f.stem, boxes, stat))
        if i % 20000 == 0:
            print(f"  {i}/{len(files)}")

    scored.sort(key=lambda x: -x[0])
    picked = scored[:size]

    img_dir, lbl_dir = out / "images" / split, out / "labels" / split
    img_dir.mkdir(parents=True, exist_ok=True)
    lbl_dir.mkdir(parents=True, exist_ok=True)

    cls_count: collections.Counter = collections.Counter()
    cond: dict[str, collections.Counter] = {k: collections.Counter()
                                            for k in ("weather", "scene", "timeofday")}
    for _, stem, boxes, stat in picked:
        src = IMAGES / split / f"{stem}.jpg"
        if not src.is_file():
            continue
        dst = img_dir / f"{stem}.jpg"
        if dst.is_symlink() or dst.exists():
            dst.unlink()
        if copy:
            import shutil
            shutil.copy2(src, dst)
        else:
            os.symlink(src, dst)
        (lbl_dir / f"{stem}.txt").write_text(
            "\n".join(f"{c} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}" for c, cx, cy, w, h in boxes) + "\n")
        cls_count.update(stat["per_class"])
        for k in cond:
            cond[k][stat["attrs"].get(k, "?")] += 1

    return {"n_avail": len(scored), "n_picked": len(picked),
            "cls": cls_count, "cond": cond}


def main() -> None:
    args = parse_args()
    out = args.out.resolve()

    stats = {
        "train": build_split("train", args.train_size, out, args.copy),
        "val": build_split("val", args.val_size, out, args.copy),
    }

    (out / "dataset.yaml").write_text("\n".join([
        "# BDD100k gộp 7 class, lấy mẫu theo chất lượng (ưu tiên class hiếm).",
        "# KHONG co traffic_sign — sign_traffic_yolo26s dam nhiem viec do.",
        "# Sinh bởi tools/dataset_processor/prepare_bdd100k_det.py",
        f"path: {out}", "train: images/train", "val: images/val", "",
        "names:", *[f"  {i}: {c}" for i, c in enumerate(CLASSES)],
    ]) + "\n")

    for split, s in stats.items():
        print(f"\n===== {split}: {s['n_picked']} / {s['n_avail']} ảnh có nhãn =====")
        total = sum(s["cls"].values())
        print(f"{'class':<16}{'box':>9}{'%':>8}")
        for c in CLASSES:
            n = s["cls"][c]
            print(f"{c:<16}{n:>9}{(n/total*100 if total else 0):>7.2f}%")
        print(f"{'TỔNG':<16}{total:>9}")
        for k, v in s["cond"].items():
            print(f"  {k}: {dict(v.most_common(4))}")

    print(f"\ndataset.yaml -> {out/'dataset.yaml'}")


if __name__ == "__main__":
    main()
