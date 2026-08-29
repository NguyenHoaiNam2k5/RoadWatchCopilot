"""Sinh danh sách ảnh train có nhân bản class hiếm, theo ngân sách slot/epoch.

Vì sao cần: tăng dữ liệu 7.000 → 20.000 ảnh làm mất cân bằng XẤU ĐI với đèn
vàng. Bộ lấy mẫu theo chất lượng đã vét gần hết ảnh có `tl_yellow` ngay từ
top-7.000, nên mở rộng chỉ thêm ảnh nhiều `car`:

    car:tl_yellow   7.000 ảnh = 22:1   →   20.000 ảnh = 66:1

Thêm dữ liệu BDD100k KHÔNG cứu được đèn vàng: cả bộ chỉ có 3.423 box `tl_yellow`
và bản 20.000 ảnh đã chứa 3.138 trong số đó (92%). Đèn vàng đã cạn nguồn.

Cách chữa là nhân bản ảnh chứa class hiếm, và để không đội thời gian train thì
bỏ bớt ảnh không chứa class hiếm nào — giữ nguyên **số lượt ảnh mỗi epoch**,
chỉ tiêu ngân sách đó vào chỗ đáng hơn.

Ultralytics đọc `train:` trỏ tới file .txt danh sách đường dẫn ảnh, và **cho
phép dòng lặp** — đó là cơ chế nhân bản ở đây. Nhãn được suy ra bằng cách thay
`/images/` thành `/labels/`, nên ảnh lặp dùng chung một file nhãn.

    python3.14 oversample_list.py --root data/RoadWatch_Dataset/detection_bdd20k
"""

from __future__ import annotations

import argparse
import collections
import random
from pathlib import Path

CLASSES = ["person", "two_wheeler", "car", "large_vehicle", "tl_red", "tl_yellow", "tl_green"]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", type=Path, required=True, help="thư mục dataset (chứa images/, labels/)")
    p.add_argument("--split", default="train")
    p.add_argument("--mult", action="append", default=None,
                   metavar="CLASS=N", help="vd: tl_yellow=4 (lặp lại được)")
    p.add_argument("--drop-common", type=int, default=4000,
                   help="bỏ bao nhiêu ảnh KHÔNG chứa class được nhân bản, để giữ ngân sách")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--out", type=Path, default=None, help="mặc định <root>/train_list.txt")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    root = args.root.resolve()
    mult = {CLASSES.index(k): int(v)
            for k, v in (m.split("=") for m in (args.mult or ["tl_yellow=4"]))}

    labels = sorted((root / "labels" / args.split).glob("*.txt"))
    if not labels:
        raise FileNotFoundError(f"Không thấy nhãn: {root / 'labels' / args.split}")

    per_image: dict[str, collections.Counter] = {}
    for f in labels:
        per_image[f.stem] = collections.Counter(
            int(line.split()[0]) for line in f.read_text().split("\n") if line.strip())

    boosted = {s for s, c in per_image.items() if set(c) & set(mult)}
    common = sorted(set(per_image) - boosted)
    random.Random(args.seed).shuffle(common)
    kept_common = set(common[:max(0, len(common) - args.drop_common)])

    slots: list[str] = []
    for stem, counts in per_image.items():
        if stem in boosted:
            slots.extend([stem] * max(mult.get(c, 1) for c in counts))
        elif stem in kept_common:
            slots.append(stem)
    random.Random(args.seed).shuffle(slots)

    out = args.out or root / f"{args.split}_list.txt"
    # Ghi dạng "./images/<split>/x.jpg": Ultralytics thay "./" bằng thư mục chứa
    # file .txt, nên danh sách chạy được ở cả local lẫn EC2 mà không phải sửa.
    out.write_text("\n".join(f"./images/{args.split}/{s}.jpg" for s in slots) + "\n")

    box: collections.Counter = collections.Counter()
    for s in slots:
        box.update(per_image[s])
    total = sum(box.values())
    print(f"ảnh gốc          : {len(per_image)}")
    print(f"ảnh được nhân bản: {len(boosted)}  ({', '.join(CLASSES[c] + '×' + str(n) for c, n in mult.items())})")
    print(f"ảnh thường bỏ đi : {args.drop_common}")
    print(f"SLOT MỖI EPOCH   : {len(slots)}  ({len(set(slots))} ảnh duy nhất)")
    print(f"\ncar:tl_yellow = {box[2] / max(box[5], 1):.0f}:1")
    print(f"{'class':<16}{'box':>10}{'%':>8}")
    for c, n in enumerate(CLASSES):
        print(f"{n:<16}{box[c]:>10}{100 * box[c] / total:>7.2f}%")
    print(f"\n-> {out}")
    print(f"Sửa dataset.yaml:  train: {out.name}")


if __name__ == "__main__":
    main()
