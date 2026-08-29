"""Lọc TT100K xuống tập biển báo tương thích QCVN 41:2019 (Việt Nam).

Khác với process_tt100k.py:
  1. Chỉ giữ biển có pictogram TRÙNG hoặc gần trùng với QCVN 41. Loại toàn bộ
     biển mang chữ Hán (ps 停, pg 让, w30 慢, p18 三轮汽车) vì Việt Nam dùng
     glyph khác hẳn.
  2. Sửa lỗi ngữ nghĩa: tiền tố `pr*` là HẾT hạn chế tốc độ (vòng xám gạch
     chéo — DP.134), không phải axle load limit. Đã kiểm chứng bằng ảnh crop.
  3. Bỏ class rỗng: chỉ ghi ra class thực sự có box, nên không còn kênh chết.
  4. Dùng cả split `other/` của TT100K (~2.3k box) mà bộ lọc cũ bỏ qua.
  5. Symlink thay vì copy — theo TRAINING_STRATEGY_HYDRANET.md mục 4.2.
     CẢNH BÁO: symlink chỉ tiết kiệm chỗ TRÊN MÁY NÀY. Thư mục kết quả nặng
     41MB nhưng không mang đi được: `tar` gói con trỏ chứ không gói ảnh. Muốn
     đẩy lên S3 thì dùng `--copy` (~11GB), hoặc chỉ đẩy labels rồi chạy lại
     script này trên EC2 sau khi đã sync `data/raw/tt100k_2021`.

Tên class đặt theo ngữ nghĩa QCVN để người Việt đọc hiểu ngay.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import random
import shutil
from pathlib import Path

RAW = Path("/home/t9/code/P-162/data/raw/tt100k_2021")
OUT = Path("/home/t9/code/P-162/data/RoadWatch_Dataset/traffic_signs_vn")

# Gộp theo tiền tố + số: nội dung số để OCR đọc sau, model chỉ học hình dáng.
PREFIX_GROUPS = {
    "pl": "speed_limit",       # P.127  tốc độ tối đa
    "il": "min_speed_limit",   # R.306  tốc độ tối thiểu
    "pr": "end_speed_limit",   # DP.134 hết hạn chế tốc độ  <-- SỬA từ axle_load_limit
    "ph": "height_limit",      # P.117  hạn chế chiều cao
    "pm": "weight_limit",      # P.115  hạn chế trọng tải
}

# Ánh xạ 1-1, tên theo QCVN. Chỉ gồm biển đã soi ảnh và xác nhận giống VN.
DIRECT = {
    "pn":  "no_stopping_parking",  # P.130  vòng xanh chữ X đỏ
    "pne": "no_entry",             # P.102  vòng đỏ gạch ngang trắng
    "p11": "no_horn",              # P.128  cấm bóp còi
    "p26": "no_truck",             # P.106  cấm ô tô tải
    "p5":  "no_uturn",             # P.124a cấm quay đầu
    "p10": "no_overtaking",        # P.125  cấm vượt
    "p23": "no_left_turn",         # P.123a cấm rẽ trái
    "p19": "no_right_turn",        # P.123b cấm rẽ phải
    "p12": "no_motorcycle",        # P.104  cấm mô tô
    "p3":  "no_passenger_car",     # P.107  cấm ô tô khách
    "p6":  "no_bicycle",           # P.110a cấm xe đạp
    "pbp": "no_bicycle",           # gộp: cấm người đi bộ + xe đạp
    "pb":  "no_vehicles",          # P.101  đường cấm (vòng đỏ rỗng)
    "i2":  "lane_bicycle",         # R.304  đường cho xe thô sơ
    "i2r": "lane_bicycle",
    "i4":  "lane_motor",           # R.303  đường cho xe cơ giới
    "i4l": "lane_motor",
    "i5":  "direction_mandatory",  # R.301  hướng đi phải theo
    "ip":  "pedestrian_crossing",  # I.423  người đi bộ sang ngang
    "w57": "w_pedestrian",         # W.224  người đi bộ cắt ngang
    "w55": "w_children",           # W.225  trẻ em
    "w13": "w_crossroad",          # W.205  đường giao nhau
    "w32": "w_roadworks",          # W.227  công trường
    "w63": "w_other_danger",       # W.245  nguy hiểm khác (!)
    "w58": "w_merge",              # W.203  đường bị hẹp / nhập làn
    "w59": "w_merge",
}

# Loại có chủ đích — ghi lại lý do để người sau không thêm nhầm lại.
EXCLUDED = {
    "ps":  "biển bát giác chữ Hán 停; VN dùng STOP/DỪNG LẠI chữ Latin",
    "pg":  "tam giác ngược chữ Hán 让; VN không có chữ trên biển này",
    "w30": "tam giác chữ Hán 慢 (chậm)",
    "p18": "cấm xe ba bánh 三轮汽车, kèm chữ Hán — đặc thù Trung Quốc",
    "p13": "cấm xe ba gác/loại xe đặc thù TQ, không có tương đương QCVN rõ ràng",
    "p27": "cấm xe chở chất nguy hiểm, pictogram khác VN",
    "p1":  "cấm chuyển làn kiểu TQ, không có tương đương QCVN rõ ràng",
    "pcl": "cấm rẽ trái cho ô tô con — biến thể TQ",
    "pw":  "hạn chế chiều ngang: chỉ ~40 box, quá hiếm để học",
}

MIN_BOXES = 60  # dưới ngưỡng này thì không đủ để học lẫn để đo


def group_of(category: str) -> str | None:
    """Trả về tên class VN, hoặc None nếu loại bỏ."""
    if category in EXCLUDED:
        return None
    if category in DIRECT:
        return DIRECT[category]
    for prefix, name in PREFIX_GROUPS.items():
        if category.startswith(prefix) and any(c.isdigit() for c in category[len(prefix):]):
            return name
    return None


def image_size(path: Path) -> tuple[int, int] | None:
    """(width, height) đọc từ header JPEG — không giải mã toàn ảnh 2048x2048."""
    from PIL import Image

    try:
        with Image.open(path) as im:
            return im.size
    except Exception:
        return None


def to_yolo(bbox: dict, w: int, h: int) -> tuple[float, float, float, float]:
    # Clip về [0,1]: TT100K có box tràn biên (bộ cũ để lọt 53 cái).
    x1 = max(0.0, min(bbox["xmin"], w))
    y1 = max(0.0, min(bbox["ymin"], h))
    x2 = max(0.0, min(bbox["xmax"], w))
    y2 = max(0.0, min(bbox["ymax"], h))
    return ((x1 + x2) / 2 / w, (y1 + y2) / 2 / h, (x2 - x1) / w, (y2 - y1) / h)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--val-ratio", type=float, default=0.2, help="Bộ cũ để 33%%, quá phí")
    ap.add_argument("--include-other", action="store_true", default=True)
    ap.add_argument(
        "--copy",
        action="store_true",
        help="Copy ảnh thật thay vì symlink. Symlink nhẹ (41MB) nhưng KHÔNG mang đi "
        "được — tar/zip sẽ chỉ gói con trỏ. Dùng cờ này khi cần đẩy lên S3 (~11GB).",
    )
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    random.seed(args.seed)

    data = json.loads((RAW / "annotations_all.json").read_text())

    # Lượt 1: đếm để loại class dưới ngưỡng.
    counts: collections.Counter = collections.Counter()
    for info in data["imgs"].values():
        if not args.include_other and info["path"].split("/")[0] == "other":
            continue
        for obj in info["objects"]:
            name = group_of(obj["category"])
            if name:
                counts[name] += 1
    kept = sorted(n for n, c in counts.items() if c >= MIN_BOXES)
    dropped_rare = {n: c for n, c in counts.items() if c < MIN_BOXES}
    cls_id = {n: i for i, n in enumerate(kept)}

    # Lượt 2: gom nhãn theo ảnh.
    per_image: dict[str, list[str]] = {}
    for info in data["imgs"].values():
        split = info["path"].split("/")[0]
        if not args.include_other and split == "other":
            continue
        src = RAW / info["path"]
        if not src.is_file():
            continue
        wanted = [o for o in info["objects"] if group_of(o["category"]) in cls_id]
        if not wanted:
            continue
        size = image_size(src)  # đọc header một lần cho mỗi ảnh, không phải mỗi box
        if size is None:
            continue
        w, h = size
        lines = []
        for obj in wanted:
            name = group_of(obj["category"])
            cx, cy, bw, bh = to_yolo(obj["bbox"], w, h)
            if bw <= 0 or bh <= 0:
                continue
            lines.append(f"{cls_id[name]} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")
        if lines:
            per_image[info["path"]] = lines

    # Chia train/val ngẫu nhiên trên toàn bộ ảnh đã lọc.
    paths = sorted(per_image)
    random.shuffle(paths)
    n_val = int(len(paths) * args.val_ratio)
    assign = {p: ("val" if i < n_val else "train") for i, p in enumerate(paths)}

    for split in ("train", "val"):
        (args.out / "images" / split).mkdir(parents=True, exist_ok=True)
        (args.out / "labels" / split).mkdir(parents=True, exist_ok=True)

    per_split = {"train": collections.Counter(), "val": collections.Counter()}
    for path, lines in per_image.items():
        split = assign[path]
        stem = Path(path).stem
        link = args.out / "images" / split / f"{stem}.jpg"
        if link.is_symlink() or link.exists():
            link.unlink()
        if args.copy:
            shutil.copy2(RAW / path, link)
        else:
            os.symlink(RAW / path, link)
        (args.out / "labels" / split / f"{stem}.txt").write_text("\n".join(lines) + "\n")
        for line in lines:
            per_split[split][kept[int(line.split()[0])]] += 1

    yaml_lines = [
        "# TT100K đã lọc theo QCVN 41:2019 — sinh bởi tools/dataset_processor/filter_tt100k_vn.py",
        f"path: {args.out}",
        "train: images/train",
        "val: images/val",
        "",
        "names:",
    ] + [f"  {i}: {n}" for i, n in enumerate(kept)]
    (args.out / "dataset.yaml").write_text("\n".join(yaml_lines) + "\n")

    total = sum(counts[n] for n in kept)
    print(f"Ảnh: {len(per_image)} (train {sum(1 for v in assign.values() if v=='train')}"
          f" / val {sum(1 for v in assign.values() if v=='val')})")
    print(f"Box: {total} | Class: {len(kept)}\n")
    print(f"{'class':<24}{'train':>7}{'val':>7}{'total':>8}")
    for n in sorted(kept, key=lambda x: -counts[x]):
        print(f"{n:<24}{per_split['train'][n]:>7}{per_split['val'][n]:>7}{counts[n]:>8}")
    if dropped_rare:
        print(f"\nBỏ vì dưới {MIN_BOXES} box: {dropped_rare}")
    print(f"\nLoại có chủ đích: {len(EXCLUDED)} nhóm — xem EXCLUDED trong script.")
    print(f"dataset.yaml -> {args.out/'dataset.yaml'}")


if __name__ == "__main__":
    main()
