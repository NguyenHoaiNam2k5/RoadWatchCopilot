"""Tách chữ số khỏi ảnh biển báo tròn — dùng chung cho cả lúc tạo dữ liệu và lúc chạy.

Cấu trúc biển (soi ảnh thật từ TT100K):

    pl / pr / ph / pm : số ĐEN trên nền TRẮNG, viền đỏ (pr viền xám)
    il                : số TRẮNG trên nền XANH

Nên không giả định được cực tính. Cách chọn: nhị phân hoá cả hai chiều rồi giữ
chiều nào cho **phần chữ chiếm thiểu số** diện tích — chữ số bao giờ cũng ít
pixel hơn nền, ở cả hai kiểu biển.

Viền màu bị cắt bỏ trước bằng cách lấy phần lõi giữa; nếu để lại, vành tròn dính
thành một thành phần liên thông khổng lồ nuốt hết chữ số.
"""

from __future__ import annotations

import cv2
import numpy as np

INNER = 0.62          # tỉ lệ lõi giữ lại; vành viền chiếm ~19% mỗi bên
OUT_SIZE = 28         # kích thước ảnh chữ số xuất ra
MIN_H_FRAC = 0.34     # chiều cao tối thiểu của chữ số so với lõi
MAX_H_FRAC = 1.02
MIN_W_FRAC = 0.05
MAX_W_FRAC = 0.62
MIN_AREA_FRAC = 0.012


def inner_crop(bgr: np.ndarray, frac: float = INNER) -> np.ndarray:
    h, w = bgr.shape[:2]
    dy, dx = int(h * (1 - frac) / 2), int(w * (1 - frac) / 2)
    return bgr[dy:h - dy, dx:w - dx]


def binarize(gray: np.ndarray) -> np.ndarray:
    """Nhị phân hoá, tự chọn cực tính sao cho phần chữ là thiểu số."""
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    _, a = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    _, b = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return a if (a > 0).mean() <= (b > 0).mean() else b


def _norm(patch: np.ndarray) -> np.ndarray:
    """Đưa một chữ số về ô vuông `OUT_SIZE`, giữ tỉ lệ, canh giữa.

    Giữ tỉ lệ là bắt buộc: kéo giãn phi tỉ lệ biến '1' thành thứ giống '8' bẹp,
    và '0' thành thứ giống '8'.
    """
    h, w = patch.shape
    s = (OUT_SIZE - 6) / max(h, w)
    rs = cv2.resize(patch, (max(1, int(round(w * s))), max(1, int(round(h * s)))),
                    interpolation=cv2.INTER_AREA)
    out = np.zeros((OUT_SIZE, OUT_SIZE), np.uint8)
    y0, x0 = (OUT_SIZE - rs.shape[0]) // 2, (OUT_SIZE - rs.shape[1]) // 2
    out[y0:y0 + rs.shape[0], x0:x0 + rs.shape[1]] = rs
    return out


def segment(bgr: np.ndarray) -> list[tuple[np.ndarray, tuple[int, int, int, int]]]:
    """Trả về [(ảnh 28x28, hộp trong lõi)] các chữ số, xếp TRÁI SANG PHẢI."""
    core = inner_crop(bgr)
    if core.size == 0 or min(core.shape[:2]) < 10:
        return []
    gray = cv2.cvtColor(core, cv2.COLOR_BGR2GRAY)
    gray = cv2.normalize(gray, None, 0, 255, cv2.NORM_MINMAX)
    bw = binarize(gray)
    bw = cv2.morphologyEx(bw, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))

    H, W = bw.shape
    n, _, stats, _ = cv2.connectedComponentsWithStats(bw, 8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if not (MIN_H_FRAC * H <= h <= MAX_H_FRAC * H):
            continue
        if not (MIN_W_FRAC * W <= w <= MAX_W_FRAC * W):
            continue
        if area < MIN_AREA_FRAC * H * W:
            continue
        out.append((_norm(bw[y:y + h, x:x + w]), (x, y, w, h)))
    out.sort(key=lambda t: t[1][0])
    return out
