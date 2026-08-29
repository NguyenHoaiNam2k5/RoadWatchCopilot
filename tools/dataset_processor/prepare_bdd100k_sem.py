"""Dựng dataset semantic segmentation 4 class cho yolo26s-sem.

    0 = background
    1 = drivable_direct       làn đang đi
    2 = drivable_alternative  làn có thể chuyển sang
    3 = lane_marking          vạch kẻ đường (vẽ ĐÈ lên drivable)

Vì sao lane vẽ đè: vạch kẻ nằm TRÊN mặt đường, và pixel vừa là mặt đường vừa là
vạch thì thông tin "vạch" hiếm hơn nên có giá trị hơn. 46% pixel vạch nằm ngoài
vùng drivable (do mask gộp cả road curb và crosswalk) nên lane phải là class độc
lập, không phải class con của drivable.

Nguồn (đã kiểm: 70,000/10,000 đủ cả ba, 0 thiếu, 0 lệch kích thước):
  - raw/bdd100k_drivable_maps/labels/    giá trị {0,1,2}, tên có hậu tố _drivable_id
  - RoadWatch_Dataset/masks_lanes/       giá trị {0,255}
  - raw/bdd100k_images_100k/images/      1280x720

⚠️ KHÔNG dùng RoadWatch_Dataset/masks_drivable/ — bản đó bị cộng lệch 1
   (gốc 0→1, 1→2, 2→0) nên giá trị 1 lại là nền chứ không phải làn đang đi.

    python3 prepare_bdd100k_sem.py --train-size 6000 --val-size 1500
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import random
from pathlib import Path

import cv2
import numpy as np

RAW = Path("/home/t9/code/P-162/data/raw")
DRIVABLE = RAW / "bdd100k_drivable_maps/labels"
LANES = Path("/home/t9/code/P-162/data/RoadWatch_Dataset/masks_lanes")
IMAGES = RAW / "bdd100k_images_100k/images"
LABELS_JSON = RAW / "bdd100k_labels/100k"
OUT = Path("/home/t9/code/P-162/data/RoadWatch_Dataset/sem_bdd4")

CLASSES = ["background", "drivable_direct", "drivable_alternative", "lane_marking"]
DRV_SUFFIX = "_drivable_id"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--train-size", type=int, default=6000)
    p.add_argument("--val-size", type=int, default=1500)
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument("--copy-images", action="store_true", default=True)
    p.add_argument("--seed", type=int, default=42)
    return p.parse_args()


def stratified_sample(stems: list[str], split: str, size: int, seed: int) -> list[str]:
    """Lấy mẫu giữ nguyên tỉ lệ ban ngày/ban đêm và thời tiết.

    Khác model detection (ưu tiên class hiếm): ở đây mọi ảnh đều có mặt đường nên
    không có class hiếm ở mức ẢNH. Điều cần giữ là tính đa dạng điều kiện — đêm
    và mưa ảnh hưởng rất mạnh tới segmentation mặt đường.
    """
    rng = random.Random(seed)
    buckets: dict[tuple, list[str]] = collections.defaultdict(list)
    for stem in stems:
        jf = LABELS_JSON / split / f"{stem}.json"
        key = ("?", "?")
        if jf.is_file():
            try:
                a = json.loads(jf.read_text()).get("attributes", {})
                key = (a.get("timeofday", "?"), a.get("weather", "?"))
            except Exception:
                pass
        buckets[key].append(stem)

    total = sum(len(v) for v in buckets.values())
    picked: list[str] = []
    for key, group in sorted(buckets.items()):
        rng.shuffle(group)
        quota = round(size * len(group) / total)
        picked.extend(group[:quota])
    rng.shuffle(picked)
    return picked[:size]


def build_mask(drv_path: Path, lane_path: Path) -> np.ndarray | None:
    drv = cv2.imread(str(drv_path), cv2.IMREAD_UNCHANGED)
    lane = cv2.imread(str(lane_path), cv2.IMREAD_UNCHANGED)
    if drv is None or lane is None or drv.shape[:2] != lane.shape[:2]:
        return None
    if drv.ndim == 3:
        drv = drv[:, :, 0]
    if lane.ndim == 3:
        lane = lane[:, :, 0]

    mask = np.zeros(drv.shape[:2], dtype=np.uint8)   # 0 = background
    mask[drv == 1] = 1                               # drivable_direct
    mask[drv == 2] = 2                               # drivable_alternative
    mask[lane == 255] = 3                            # lane_marking ĐÈ lên trên
    return mask


def build_split(split: str, size: int, out: Path, seed: int) -> dict:
    drv = {p.stem[:-len(DRV_SUFFIX)] if p.stem.endswith(DRV_SUFFIX) else p.stem: p
           for p in (DRIVABLE / split).glob("*.png")}
    lane = {p.stem: p for p in (LANES / split).glob("*.png")}
    imgs = {p.stem for p in (IMAGES / split).glob("*.jpg")}
    usable = sorted(set(drv) & set(lane) & imgs)
    print(f"[{split}] {len(usable)} ảnh có đủ ảnh + drivable + lane")

    picked = stratified_sample(usable, split, size, seed)
    img_dir, mask_dir = out / "images" / split, out / "masks" / split
    img_dir.mkdir(parents=True, exist_ok=True)
    mask_dir.mkdir(parents=True, exist_ok=True)

    px = collections.Counter()
    written = no_lane = 0
    for i, stem in enumerate(picked, 1):
        mask = build_mask(drv[stem], lane[stem])
        if mask is None:
            continue
        cv2.imwrite(str(mask_dir / f"{stem}.png"), mask)
        dst = img_dir / f"{stem}.jpg"
        if dst.is_symlink() or dst.exists():
            dst.unlink()
        os.symlink(IMAGES / split / f"{stem}.jpg", dst)
        vals, counts = np.unique(mask, return_counts=True)
        px.update(dict(zip(vals.tolist(), counts.tolist())))
        if 3 not in vals:
            no_lane += 1
        written += 1
        if i % 2000 == 0:
            print(f"  {i}/{len(picked)}")
    return {"n": written, "px": px, "no_lane": no_lane}


def main() -> None:
    args = parse_args()
    out = args.out.resolve()
    stats = {
        "train": build_split("train", args.train_size, out, args.seed),
        "val": build_split("val", args.val_size, out, args.seed + 1),
    }

    (out / "dataset.yaml").write_text("\n".join([
        "# BDD100k semantic 4 class — sinh bởi tools/dataset_processor/prepare_bdd100k_sem.py",
        f"path: {out}", "train: images/train", "val: images/val", "",
        "masks_dir: masks", "",
        "names:", *[f"  {i}: {c}" for i, c in enumerate(CLASSES)],
    ]) + "\n")

    for split, s in stats.items():
        tot = sum(s["px"].values())
        print(f"\n===== {split}: {s['n']} ảnh =====")
        print(f"{'class':<24}{'pixel %':>10}")
        for i, c in enumerate(CLASSES):
            print(f"{c:<24}{s['px'][i]/tot*100:>9.2f}%")
        print(f"  ảnh không có vạch kẻ: {s['no_lane']} ({s['no_lane']/max(s['n'],1)*100:.1f}%)")
        bg, lane = s["px"][0], s["px"][3]
        print(f"  mất cân bằng background : lane_marking = {bg/max(lane,1):.0f}:1")
    print(f"\ndataset.yaml -> {out/'dataset.yaml'}")


if __name__ == "__main__":
    main()
