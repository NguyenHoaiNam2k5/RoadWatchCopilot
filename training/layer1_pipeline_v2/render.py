"""Vẽ toàn bộ đầu ra Tầng 1 lên khung hình.

Nhãn dùng tiếng Việt KHÔNG dấu — `cv2.putText` chỉ có font Hershey, ký tự có
dấu sẽ ra ô vuông. Các script predict.py sẵn có trong repo cũng làm vậy.

Thứ tự vẽ có chủ đích: mặt nạ nằm dưới cùng, rồi hành lang làn, rồi bbox, HUD
trên cùng. Vẽ ngược lại thì lớp phủ mờ sẽ làm nhạt chính các bbox.
"""

from __future__ import annotations

import cv2
import numpy as np

from lanes import DRIVABLE_ALT, DRIVABLE_DIRECT, LANE_MARKING

FONT = cv2.FONT_HERSHEY_SIMPLEX

# BGR. Đèn giao thông giữ đúng màu thật của nó để soi lỗi bằng mắt cho nhanh.
CLASS_COLORS = {
    "person": (0, 200, 255),
    "two_wheeler": (0, 255, 255),
    "car": (0, 220, 0),
    "large_vehicle": (255, 140, 0),
    "tl_red": (0, 0, 255),
    "tl_yellow": (0, 215, 255),
    "tl_green": (0, 255, 120),
}
SIGN_COLOR = (255, 0, 220)
MASK_COLORS = {DRIVABLE_DIRECT: (0, 180, 0), DRIVABLE_ALT: (200, 90, 0), LANE_MARKING: (0, 0, 220)}
LANE_LEFT_COLOR = (255, 255, 0)
LANE_RIGHT_COLOR = (255, 200, 0)
CORRIDOR_COLOR = (255, 220, 0)

HUD_BG = (24, 24, 24)


def _label(img: np.ndarray, text: str, x: int, y: int, color: tuple[int, int, int],
           scale: float = 0.5, thick: int = 1) -> None:
    """Chữ có nền đặc — chữ trắng trần trên nền trời sáng là không đọc được."""
    (tw, th), base = cv2.getTextSize(text, FONT, scale, thick)
    y = max(y, th + 4)
    cv2.rectangle(img, (x, y - th - base - 2), (x + tw + 6, y + 1), color, -1)
    cv2.putText(img, text, (x + 3, y - base + 1), FONT, scale, (0, 0, 0), thick, cv2.LINE_AA)


def draw_mask(frame: np.ndarray, mask: np.ndarray | None, alpha: float = 0.35) -> np.ndarray:
    """Phủ màu CHỈ ở nơi có mặt nạ. Ngoài vùng đó giữ nguyên pixel gốc.

    Bản trước dựng `overlay = zeros_like(frame)` rồi `addWeighted` lên **toàn
    ảnh**. Chỗ không có mặt nạ thì overlay là màu ĐEN, nên kết quả là
    `frame*(1-alpha)` — cả bầu trời, cây cối, nhà cửa đều bị tối đi đúng bằng
    `alpha`. Đo trên khung 2654: trời **-36.7%**, cây **-37.4%**, khớp y hệt
    mức -35% mà `alpha = 0.35` sinh ra.

    Video demo vì thế tối hơn hẳn video gốc, và người xem dễ tưởng camera phơi
    sáng kém chứ không nghĩ là lỗi vẽ.

    (Cùng lỗi này có trong `training/sem_yolo26s/predict.py` — nơi bản đầu tiên
    của hàm này được chép ra.)
    """
    if mask is None:
        return frame
    if mask.shape[:2] != frame.shape[:2]:
        mask = cv2.resize(mask, (frame.shape[1], frame.shape[0]),
                          interpolation=cv2.INTER_NEAREST)
    out = frame.copy()
    overlay = np.zeros_like(frame)
    region = np.zeros(mask.shape, dtype=bool)
    for cls, color in MASK_COLORS.items():
        if cls == LANE_MARKING:
            continue
        sel = mask == cls
        overlay[sel] = color
        region |= sel
    if region.any():
        blended = cv2.addWeighted(frame, 1 - alpha, overlay, alpha, 0)
        out[region] = blended[region]      # <- chỉ ghi đè TRONG vùng mặt nạ
    # Vạch kẻ vẽ đặc: quá mảnh, pha mờ là biến mất.
    out[mask == LANE_MARKING] = MASK_COLORS[LANE_MARKING]
    return out


def draw_lanes(frame: np.ndarray, lanes: dict) -> None:
    left = np.asarray(lanes.get("left_lane") or [], dtype=np.int32)
    right = np.asarray(lanes.get("right_lane") or [], dtype=np.int32)
    if len(left) >= 2 and len(right) >= 2:
        corridor = np.vstack([left, right[::-1]])
        shade = frame.copy()
        cv2.fillPoly(shade, [corridor], CORRIDOR_COLOR)
        cv2.addWeighted(shade, 0.18, frame, 0.82, 0, dst=frame)
    for pts, color in ((left, LANE_LEFT_COLOR), (right, LANE_RIGHT_COLOR)):
        if len(pts) >= 2:
            cv2.polylines(frame, [pts], False, color, 4, cv2.LINE_AA)
            for x, y in pts[::3]:
                cv2.circle(frame, (int(x), int(y)), 4, color, -1, cv2.LINE_AA)


def _dashed_rect(img, p1, p2, color, thick=2, dash=12):
    """Khung nét đứt — dùng cho hộp đang COASTING (Kalman dự đoán, không có
    detection ở khung này). Người xem phải phân biệt được ngay 'máy đang thấy'
    với 'máy đang đoán'."""
    x1, y1 = p1
    x2, y2 = p2
    for x in range(x1, x2, dash * 2):
        cv2.line(img, (x, y1), (min(x + dash, x2), y1), color, thick)
        cv2.line(img, (x, y2), (min(x + dash, x2), y2), color, thick)
    for y in range(y1, y2, dash * 2):
        cv2.line(img, (x1, y), (x1, min(y + dash, y2)), color, thick)
        cv2.line(img, (x2, y), (x2, min(y + dash, y2)), color, thick)


def draw_objects(frame: np.ndarray, objects: list[dict]) -> None:
    # Vẽ vật ở xa trước: vật gần đè lên trên, đúng thứ tự che khuất trong thực tế.
    for obj in sorted(objects, key=lambda o: -o["depth_z"]):
        x1, y1, x2, y2 = (int(v) for v in obj["bbox"])
        info = obj["extra_info"]
        is_sign = info.get("source") == "signs"
        color = SIGN_COLOR if is_sign else CLASS_COLORS.get(obj["class_name"], (200, 200, 200))
        if info.get("coasted"):
            _dashed_rect(frame, (x1, y1), (x2, y2), color, 2)
        else:
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        z = obj["depth_z"]
        tid = info.get("track_id")
        text = f"#{tid} " if tid is not None else ""
        text += f"{obj['class_name']} {obj['confidence']:.2f}"
        # Số đọc được trên biển báo — thứ khiến cảnh báo nói được "giới hạn 60"
        # thay vì "có biển giới hạn tốc độ".
        if info.get("value") is not None:
            text += f"  = {info['value']}"
        if z > 0:
            text += f" | {z:.1f}m"
        if info.get("coasted"):
            text += " ~"
        _label(frame, text, x1, y1 - 2, color)


def draw_hud(frame: np.ndarray, payload: dict, extras: dict) -> None:
    h, w = frame.shape[:2]
    lines = [
        f"frame {payload['frame_metadata']['frame_id']}  t={payload['frame_metadata']['timestamp']:.2f}s",
        f"scene: {payload['scene_understanding']['weather']} / {payload['scene_understanding']['lighting']}",
        f"objects: {extras['n_obj']} ({extras['n_sign']} bien bao)   {extras['track_state']}",
        f"lane: {extras['lane_state']}",
        f"nearest: {extras['nearest']}   horizon {extras['horizon']}",
        f"GPU/frame: {extras['gpu_ms']:.1f} ms   pipeline {extras['fps']:.1f} fps",
    ]
    pad, lh = 10, 22
    box_w = 430
    box_h = pad * 2 + lh * len(lines)
    panel = frame[6:6 + box_h, 6:6 + box_w]
    cv2.addWeighted(panel, 0.25, np.full_like(panel, HUD_BG), 0.75, 0, dst=panel)
    for i, line in enumerate(lines):
        cv2.putText(frame, line, (6 + pad, 6 + pad + lh * (i + 1) - 6), FONT, 0.52,
                    (255, 255, 255), 1, cv2.LINE_AA)

    legend = [("lan dang di", MASK_COLORS[DRIVABLE_DIRECT]),
              ("lan khac", MASK_COLORS[DRIVABLE_ALT]),
              ("vach ke (mask)", MASK_COLORS[LANE_MARKING]),
              ("bien lan (fit)", LANE_LEFT_COLOR),
              ("bien bao", SIGN_COLOR)]
    legend.append(("net dut = Kalman doan", (200, 200, 200)))
    y0 = h - 12 - len(legend) * 24
    for i, (txt, col) in enumerate(legend):
        y = y0 + i * 24
        cv2.rectangle(frame, (12, y), (34, y + 16), col, -1)
        cv2.putText(frame, txt, (42, y + 14), FONT, 0.5, (255, 255, 255), 1, cv2.LINE_AA)


def compose(frame: np.ndarray, mask: np.ndarray | None, lanes: dict,
            payload: dict, extras: dict) -> np.ndarray:
    out = draw_mask(frame, mask)
    draw_lanes(out, lanes)
    draw_objects(out, payload["objects"])
    draw_hud(out, payload, extras)
    return out
