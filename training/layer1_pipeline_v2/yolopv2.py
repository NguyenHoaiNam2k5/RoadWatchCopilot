"""YOLOPv2 — chỉ lấy hai nhánh phân vùng, BỎ nhánh nhận diện vật thể.

Vì sao bỏ nhánh detection: nó trùng chức năng với `BEST_detection_bdd7_ep18.pt`,
mà bản của ta hơn hẳn ở đúng thứ dự án cần — 7 class có tách **màu đèn giao
thông** (`tl_red`/`tl_yellow`/`tl_green`), còn YOLOPv2 chỉ có một class `car` gộp.
Chạy hai bộ nhận diện song song là trả tiền hai lần cho một việc, rồi lại phải
hợp nhất hai bộ hộp mâu thuẫn nhau.

⚠️ **Bỏ được đến đâu.** `yolopv2.pt` là TorchScript đã **trace**, forward là một
đồ thị duy nhất trả `(detection, drivable, lane)`. Không cắt được các lớp tích
chập của nhánh detection ra khỏi đồ thị. Cái bỏ được là toàn bộ **hậu xử lý**:
giải mã anchor + NMS. Đo thật trên RTX 3060 @640:

    forward không hậu xử lý       11.44 ms
    forward + 2 mask              12.21 ms   <- bản này
    forward + 2 mask + NMS det    13.98 ms   <- bản đầy đủ

Tiết kiệm **1.77 ms/khung (12.7%)**. Có thật, nhưng đừng nhầm là "đã gỡ nhánh
detection" — đúng hơn là **đã ngừng trả tiền hậu xử lý cho nó**.

VÌ SAO ĐỔI SANG YOLOPv2: `sem_yolo26s` có `lane_marking` IoU chỉ **0.2868**, và đó
là nút thắt của toàn bộ việc trích xuất làn ở bản v1. YOLOPv2 có nhánh lane line
huấn luyện riêng trên BDD100K. Cái giá là **38.96M tham số so với 6.49M**.
"""

from __future__ import annotations

import cv2
import numpy as np
import torch

# Model xuất mask ở đúng kích thước này, không phải kích thước khung hình gốc.
MODEL_W, MODEL_H = 1280, 720

# Không gian nhãn GIỮ NGUYÊN như `sem_yolo26s` để `lanes.py` dùng lại được
# nguyên vẹn — và để so sánh v1/v2 chỉ khác đúng một biến: nguồn mặt nạ.
BACKGROUND, DRIVABLE, LANE = 0, 1, 3


def letterbox(img: np.ndarray, new_shape: int = 640, stride: int = 32,
              color: tuple[int, int, int] = (114, 114, 114)):
    """Resize giữ tỉ lệ rồi đệm viền. Trả về cả số hàng đệm trên/dưới.

    Trả `top` và chiều cao thật là cần thiết: utils gốc của YOLOPv2 hardcode
    `[:, :, 12:372, :]` để cắt phần đệm — con số chỉ đúng cho đầu vào cao 384
    (tức `imgsz = 640` với ảnh 1280×720). Đổi `imgsz` mà giữ hằng số đó là cắt
    nhầm chỗ và mặt nạ lệch. Tính từ letterbox thì mọi `imgsz` đều đúng.
    """
    shape = img.shape[:2]
    r = min(new_shape / shape[0], new_shape / shape[1])
    new_unpad = (int(round(shape[1] * r)), int(round(shape[0] * r)))
    dw = (new_shape - new_unpad[0]) % stride / 2
    dh = (new_shape - new_unpad[1]) % stride / 2
    if shape[::-1] != new_unpad:
        img = cv2.resize(img, new_unpad, interpolation=cv2.INTER_LINEAR)
    top, bottom = int(round(dh - 0.1)), int(round(dh + 0.1))
    left, right = int(round(dw - 0.1)), int(round(dw + 0.1))
    out = cv2.copyMakeBorder(img, top, bottom, left, right, cv2.BORDER_CONSTANT, value=color)
    return out, top, new_unpad[1]


class YolopV2Seg:
    """Bọc YOLOPv2, chỉ trả hai mặt nạ đã gộp về không gian nhãn của `sem_yolo26s`."""

    def __init__(self, weights: str, device: str = "cuda:0", fp16: bool = True,
                 imgsz: int = 640) -> None:
        self.device = torch.device(device if torch.cuda.is_available() else "cpu")
        self.fp16 = fp16 and self.device.type == "cuda"
        self.imgsz = imgsz
        model = torch.jit.load(weights, map_location=self.device).eval()
        self.model = model.half() if self.fp16 else model.float()

    @property
    def params_m(self) -> float:
        return sum(p.numel() for p in self.model.parameters()) / 1e6

    def _prep(self, frame: np.ndarray) -> torch.Tensor:
        disp = cv2.resize(frame, (MODEL_W, MODEL_H), interpolation=cv2.INTER_LINEAR)
        img, self._pad_top, self._real_h = letterbox(disp, self.imgsz)
        t = torch.from_numpy(img[:, :, ::-1].transpose(2, 0, 1).copy()).to(self.device)
        t = t.half() if self.fp16 else t.float()
        return t.unsqueeze(0).div_(255.0)

    def _crop(self, x: torch.Tensor) -> torch.Tensor:
        """Bỏ phần đệm letterbox. Biên tính từ letterbox, KHÔNG hardcode."""
        t, hgt = self._pad_top, self._real_h
        return x[:, :, t:t + hgt, :]

    def __call__(self, frame: np.ndarray) -> np.ndarray:
        """Trả về MỘT mặt nạ uint8 cùng kích thước khung hình gốc.

        Giá trị: 0 = nền, 1 = vùng chạy được, 3 = vạch kẻ đường.

        Không có class 2 (`drivable_alternative`): YOLOPv2 chỉ có **một** class
        drivable, không tách "làn của tôi" với "làn chuyển sang được". Đây là mất
        mát thật so với `sem_yolo26s` — Cut-in Detection ở Tầng 2 cần đúng phân
        biệt đó. Đổi lại là nhánh vạch kẻ tốt hơn hẳn.
        """
        with torch.no_grad():
            _det, area_logits, lane_logits = self.model(self._prep(frame))
            da = torch.max(self._crop(area_logits), 1)[1]
            ll = torch.round(self._crop(lane_logits)).squeeze(1)
        da = da.int().squeeze().cpu().numpy()
        ll = ll.int().squeeze().cpu().numpy()

        mask = np.zeros(da.shape, dtype=np.uint8)
        mask[da > 0] = DRIVABLE
        mask[ll > 0] = LANE          # vạch kẻ đè lên vùng chạy được
        h, w = frame.shape[:2]
        if mask.shape != (h, w):
            mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_NEAREST)
        return mask
