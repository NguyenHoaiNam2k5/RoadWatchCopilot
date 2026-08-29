"""Ước lượng `SceneUnderstanding` — thời tiết + điều kiện chiếu sáng.

⚠️ ĐÂY LÀ HEURISTIC, KHÔNG PHẢI MODEL. Không model nào trong bốn model Tầng 1
xuất ra trường này, nhưng `contracts.py` bắt buộc phải có nó. Đúng chỗ của việc
này là Tầng 4 (SLM phân tích ngữ cảnh) — xem ARCHITECTURE.md mục 5.

Điều kiện chiếu sáng đo được đáng tin (độ sáng ảnh là tín hiệu trực tiếp).
Thời tiết thì KHÔNG: sương mù còn suy ra được từ "sáng nhưng phẳng, bạc màu",
còn **mưa thì heuristic một khung hình không nhận ra được**. Vì vậy nhánh
`rainy` chỉ bật khi người dùng ép bằng `--weather rainy`. Đoán bừa còn tệ hơn
là không đoán: Tầng 4 sẽ nới ngưỡng TTC dựa trên trường này.
"""

from __future__ import annotations

from collections import Counter, deque

import cv2
import numpy as np

# Ngưỡng đặt theo giá trị kênh V trung bình (HSV, thang 0-255).
DAY_V = 110.0
NIGHT_V = 55.0
# Sương mù: sáng đều nhưng tương phản thấp và độ bão hoà màu thấp.
FOG_CONTRAST = 28.0
FOG_SATURATION = 45.0
FOG_MIN_V = 80.0


def measure(frame: np.ndarray) -> dict[str, float]:
    """Ba đại lượng thô để suy ra cảnh. Trả về luôn để báo cáo còn kiểm chứng được."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return {
        "brightness_v": float(hsv[..., 2].mean()),
        "saturation_s": float(hsv[..., 1].mean()),
        "contrast_std": float(gray.std()),
    }


def classify(m: dict[str, float]) -> tuple[str, str]:
    v, s, c = m["brightness_v"], m["saturation_s"], m["contrast_std"]
    if v >= DAY_V:
        lighting = "day"
    elif v < NIGHT_V:
        lighting = "night"
    else:
        lighting = "twilight"
    foggy = c < FOG_CONTRAST and s < FOG_SATURATION and v >= FOG_MIN_V
    return ("foggy" if foggy else "clear"), lighting


class SceneSmoother:
    """Lấy đa số trên cửa sổ trượt.

    Không có bộ lọc này, một khung hình chui qua gầm cầu là đủ lật `day` sang
    `night` rồi lật lại — Tầng 4 sẽ thấy ngữ cảnh nhấp nháy vô nghĩa.
    """

    def __init__(self, window: int = 15) -> None:
        self.weather: deque[str] = deque(maxlen=window)
        self.lighting: deque[str] = deque(maxlen=window)

    def update(self, weather: str, lighting: str) -> tuple[str, str]:
        self.weather.append(weather)
        self.lighting.append(lighting)
        return (Counter(self.weather).most_common(1)[0][0],
                Counter(self.lighting).most_common(1)[0][0])
