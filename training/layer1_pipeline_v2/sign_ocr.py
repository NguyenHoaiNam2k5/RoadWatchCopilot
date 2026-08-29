"""Đọc CON SỐ trên biển báo bằng PP-OCRv3 (RapidOCR / onnxruntime).

Model biển báo chỉ trả về LOẠI biển (`speed_limit`), không trả về giá trị. Module
này đọc con số, để cảnh báo Tầng 4 nói được *"giới hạn 60"* thay vì *"có biển
giới hạn tốc độ"*.

Vì sao PP-OCRv3 chứ không tự viết: đây là dòng OCR nhẹ chuẩn công nghiệp hiện
nay — bản mobile của PaddleOCR port sang ONNX, bỏ được phụ thuộc PaddlePaddle
nặng. Tổng **13.1 MB**: det 2.3 + rec 10.2 + cls 0.6.

    pip install --user --break-system-packages rapidocr-onnxruntime

TIỀN XỬ LÝ — đo trên 120 biển TT100K, và kết quả ngược hẳn trực giác:

    crop NGUYÊN (cả vành viền) -> 320px    90.0% đúng, 100% chính xác khi đọc ra
    crop nguyên x4                          90.0%
    chỉ lấy LÕI 0.75 -> 320px               61.7%
    chỉ lấy LÕI 0.62 -> 200px               11.7%   <-- thảm hoạ

Cắt vành viền đi để "chỉ còn chữ số" làm sập độ chính xác từ 90% xuống 11.7%:
tầng **det** của PP-OCR cần vành tròn làm ngữ cảnh để khoanh đúng vùng chữ. Đừng
tối ưu bước này bằng cảm tính — nó đã được đo.

TÍNH CHẤT QUÝ: **khi đọc ra được thì đúng 100%** (trên 120 mẫu). Nó chỉ bỏ sót,
không đọc sai. Với hệ thống an toàn, bỏ sót an toàn hơn nhiều so với đọc nhầm
"100" thành "10".

> ⚠️ **Chi phí ~183 ms/lần trên CPU** (onnxruntime không có GPU provider ở máy
> này). Trên đường chạy real-time thì đây là việc của **luồng nền**, đúng như cơ
> chế bất đồng bộ của Tầng 4. Ở đây gọi đồng bộ vì chỉ dựng video offline, và
> biển có số rất hiếm — cả `test_video3.mp4` 3 phút chỉ có 27 lần xuất hiện.
"""

from __future__ import annotations

import cv2
import numpy as np

# Bội số của 5 từ 5 đến 120 — QCVN 41 không dùng giá trị ngoài tập này.
_SPEEDS = frozenset(range(5, 125, 5))

# Tập giá trị hợp lệ theo LOẠI biển. OCR đọc sai thì bị loại ở đây, không lọt ra.
VALID = {
    "speed_limit": _SPEEDS,
    "end_speed_limit": _SPEEDS,
    "min_speed_limit": _SPEEDS,
    "weight_limit": frozenset(range(1, 81)),          # tấn
    "height_limit": frozenset(),                       # xem ghi chú dưới
}
NUMERIC_CLASSES = frozenset(VALID)

UPSCALE_TO = 320       # cạnh dài sau phóng to; 320 và x4 cho kết quả như nhau
MIN_BOX_PX = 20        # nhỏ hơn thì chữ số không còn đủ pixel để đọc


class SignOcr:
    """Đọc số trên một crop biển báo. Lười nạp model để không tốn nếu không dùng."""

    def __init__(self, min_box_px: int = MIN_BOX_PX) -> None:
        self.min_box_px = min_box_px
        self._engine = None
        self.calls = 0
        self.ms = 0.0

    def _lazy(self):
        if self._engine is None:
            from rapidocr_onnxruntime import RapidOCR
            self._engine = RapidOCR()
        return self._engine

    @staticmethod
    def _parse(results, allowed: frozenset[int]) -> tuple[int | None, float]:
        """Lấy số hợp lệ có điểm cao nhất. Không có thì trả None — KHÔNG đoán bừa."""
        best, best_score = None, 0.0
        for item in results or []:
            text, score = item[1], float(item[2])
            digits = "".join(c for c in text if c.isdigit())
            if not digits:
                continue
            value = int(digits)
            # Loại ở đây là chốt chặn cuối: có lần OCR đọc biển '90' nghiêng
            # thành '06'. 6 không phải bội số của 5 nên bị chặn.
            if allowed and value not in allowed:
                continue
            if score > best_score:
                best, best_score = value, score
        return best, best_score

    def read(self, frame: np.ndarray, box: list[float], cls_name: str) -> tuple[int | None, float]:
        """Đọc số trên biển `cls_name` tại `box` của `frame`."""
        import time

        allowed = VALID.get(cls_name)
        if allowed is None or not allowed:
            return None, 0.0
        x1, y1, x2, y2 = (int(v) for v in box)
        if min(x2 - x1, y2 - y1) < self.min_box_px:
            return None, 0.0
        h, w = frame.shape[:2]
        pad = int(0.12 * (x2 - x1))          # chừa lề: cắt sát vành làm det trượt
        crop = frame[max(0, y1 - pad):min(h, y2 + pad), max(0, x1 - pad):min(w, x2 + pad)]
        if crop.size == 0:
            return None, 0.0
        scale = max(1.0, UPSCALE_TO / max(crop.shape[:2]))
        big = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

        t0 = time.perf_counter()
        try:
            results, _ = self._lazy()(big)
        except Exception:
            results = None
        self.ms += (time.perf_counter() - t0) * 1000
        self.calls += 1
        return self._parse(results, allowed)


class ValueVoter:
    """Bỏ phiếu giá trị theo TRACK biển báo, cộng dồn qua các khung hình.

    Một biển xuất hiện hàng chục khung và **to dần khi xe tiến lại**. Đọc một
    khung là canh bạc; cộng dồn nhiều khung thì lần đọc rõ nhất sẽ thắng.

    Phiếu có TRỌNG SỐ theo `điểm OCR × bề rộng hộp`: quan sát ở gần vừa nét hơn
    vừa đáng tin hơn, và nên lấn át quan sát lúc biển còn ở xa.
    """

    def __init__(self, min_weight: float = 12.0) -> None:
        self.min_weight = min_weight
        self.votes: dict[int, dict[int, float]] = {}

    def add(self, track_id: int, value: int, score: float, box_w: float) -> None:
        self.votes.setdefault(track_id, {})
        self.votes[track_id][value] = self.votes[track_id].get(value, 0.0) + score * box_w

    def best(self, track_id: int) -> tuple[int | None, float]:
        v = self.votes.get(track_id)
        if not v:
            return None, 0.0
        value, weight = max(v.items(), key=lambda kv: kv[1])
        return (value, weight) if weight >= self.min_weight else (None, weight)
