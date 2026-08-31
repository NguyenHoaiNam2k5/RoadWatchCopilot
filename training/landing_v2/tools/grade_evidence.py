"""Đưa khung hình đã suy luận về đúng tông của landing page.

Ảnh dashcam thô đặt trên nền gần trắng của trang sẽ nhảy ra như một mảnh dán:
độ bão hoà cao, vùng tối sâu, sắc xanh lá của cây lấn át bảng màu xanh–đỏ của
trang. Ba bước dưới đây kéo ảnh về gần nền mà không đụng tới phần overlay —
overlay vốn đã vẽ đúng token màu ngay từ lúc suy luận.

    /usr/bin/python3.14 training/landing_v2/tools/grade_evidence.py IN OUT [--width 1600]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

# --surface-0 của trang, oklch(0.986 0.002 255) -> sRGB, ở dạng BGR
GROUND = np.array([250.0, 249.0, 247.0], dtype=np.float32)

SATURATION = 0.72  # giảm bão hoà: trời và cây bớt tranh chấp với màu overlay
LIFT = 0.08        # kéo toàn ảnh về phía nền trang
SHADOW_LIFT = 0.16  # nâng riêng vùng tối, nơi ảnh "nặng" nhất so với trang


def grade(img: np.ndarray) -> np.ndarray:
    f = img.astype(np.float32)

    hsv = cv2.cvtColor(f / 255.0, cv2.COLOR_BGR2HSV)
    hsv[..., 1] *= SATURATION
    f = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR) * 255.0

    # Nâng vùng tối nhiều hơn vùng sáng: giữ được tương phản của overlay mà
    # vẫn bỏ được các mảng đen đặc vốn không có ở đâu khác trên trang.
    lum = f.mean(axis=2, keepdims=True) / 255.0
    weight = LIFT + SHADOW_LIFT * (1.0 - lum) ** 2
    f = f * (1.0 - weight) + GROUND * weight

    return np.clip(f, 0, 255).astype(np.uint8)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--quality", type=int, default=82)
    args = ap.parse_args()

    img = cv2.imread(args.src)
    if img is None:
        raise SystemExit(f"Không đọc được {args.src}")
    h, w = img.shape[:2]
    if w != args.width:
        img = cv2.resize(img, (args.width, round(h * args.width / w)),
                         interpolation=cv2.INTER_AREA)
    out = Path(args.dst)
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), grade(img), [cv2.IMWRITE_JPEG_QUALITY, args.quality])
    print(f"{out}  {out.stat().st_size / 1024:.1f} KB  {img.shape[1]}x{img.shape[0]}")


if __name__ == "__main__":
    main()
