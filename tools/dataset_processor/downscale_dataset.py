"""Hạ ảnh dataset YOLO xuống cạnh dài cố định, một lần, offline.

Vì sao cần: TT100K là ảnh 2048x2048. Khi train ở imgsz=1280, mỗi epoch phải
giải mã JPEG 2048px rồi resize xuống 1280 — làm lại y hệt 100 lần. Đo trên
RTX 3060: GPU chỉ chạy 12-18%, nghẽn hoàn toàn ở CPU decode.

Hạ sẵn xuống 1280 thì mỗi epoch decode ít hơn ~2.5 lần số pixel và bỏ luôn
bước resize.

QUAN TRỌNG: nhãn YOLO đã chuẩn hoá (cx, cy, w, h là tỉ lệ 0-1) nên KHÔNG cần
sửa gì khi đổi kích thước ảnh — chỉ copy nguyên file .txt.

    python3 downscale_dataset.py --src <dataset_dir> --dst <out_dir> --size 1280
"""

from __future__ import annotations

import argparse
import shutil
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

SPLITS = ("train", "val")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--src", type=Path, required=True)
    p.add_argument("--dst", type=Path, required=True)
    p.add_argument("--size", type=int, default=1280, help="cạnh dài sau khi hạ")
    p.add_argument("--quality", type=int, default=92)
    p.add_argument("--workers", type=int, default=0, help="0 = tất cả CPU")
    return p.parse_args()


def resize_one(job: tuple[str, str, int, int]) -> tuple[int, int]:
    """Trả về (bytes gốc, bytes sau) để thống kê. Bỏ qua ảnh đã nhỏ hơn size."""
    src, dst, size, quality = job
    import cv2

    img = cv2.imread(src)
    if img is None:
        return (0, 0)
    before = Path(src).stat().st_size
    h, w = img.shape[:2]
    longest = max(h, w)
    if longest > size:
        scale = size / longest
        # INTER_AREA là phép nội suy đúng cho thu nhỏ (trung bình vùng),
        # giữ được nét pictogram biển báo tốt hơn INTER_LINEAR.
        img = cv2.resize(img, (round(w * scale), round(h * scale)),
                         interpolation=cv2.INTER_AREA)
    cv2.imwrite(dst, img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return (before, Path(dst).stat().st_size)


def main() -> None:
    args = parse_args()
    src, dst = args.src.resolve(), args.dst.resolve()
    if not (src / "dataset.yaml").is_file():
        raise FileNotFoundError(f"Không thấy {src/'dataset.yaml'}")

    jobs: list[tuple[str, str, int, int]] = []
    for split in SPLITS:
        (dst / "images" / split).mkdir(parents=True, exist_ok=True)
        (dst / "labels" / split).mkdir(parents=True, exist_ok=True)
        for img in sorted((src / "images" / split).iterdir()):
            if img.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                continue
            out = dst / "images" / split / f"{img.stem}.jpg"
            jobs.append((str(img), str(out), args.size, args.quality))
            # Nhãn chuẩn hoá -> copy nguyên, không đụng toạ độ.
            lbl = src / "labels" / split / f"{img.stem}.txt"
            if lbl.is_file():
                shutil.copy2(lbl, dst / "labels" / split / lbl.name)

    print(f"Hạ {len(jobs)} ảnh xuống cạnh dài {args.size}px ...")
    workers = args.workers or None
    total_before = total_after = 0
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for i, (b, a) in enumerate(ex.map(resize_one, jobs, chunksize=32), 1):
            total_before += b
            total_after += a
            if i % 2000 == 0:
                print(f"  {i}/{len(jobs)}")

    # dataset.yaml mới với path trỏ vào thư mục đích.
    names_block: list[str] = []
    keep = False
    for line in (src / "dataset.yaml").read_text().splitlines():
        if line.startswith("names:"):
            keep = True
        if keep:
            names_block.append(line)
    (dst / "dataset.yaml").write_text("\n".join([
        f"# Bản hạ {args.size}px của {src.name} — sinh bởi downscale_dataset.py",
        f"path: {dst}", "train: images/train", "val: images/val", "",
        *names_block,
    ]) + "\n")

    gb = lambda n: n / 1024**3
    print(f"\nXong. {gb(total_before):.2f} GB -> {gb(total_after):.2f} GB "
          f"(còn {total_after/max(total_before,1)*100:.0f}%)")
    for split in SPLITS:
        n_i = len(list((dst / "images" / split).iterdir()))
        n_l = len(list((dst / "labels" / split).iterdir()))
        print(f"  {split}: {n_i} ảnh / {n_l} nhãn" + ("" if n_i == n_l else "  <-- LỆCH!"))
    print(f"dataset.yaml -> {dst/'dataset.yaml'}")


if __name__ == "__main__":
    main()
