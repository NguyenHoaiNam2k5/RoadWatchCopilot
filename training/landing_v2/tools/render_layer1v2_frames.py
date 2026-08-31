"""Chạy test_video3 qua layer1_pipeline_v2 với bảng màu của landing page.

Chỉ thay MÀU VẼ và bỏ panel HUD — toàn bộ model, ngưỡng, lịch chạy và logic
giữ nguyên của pipeline. Mục đích là để khung hình đặt cạnh nhau trên trang
không đá nhau về màu, chứ không phải làm kết quả trông khác đi.

    /usr/bin/python3.14 training/landing_v2/tools/render_layer1v2_frames.py \
        --start-frame 1500 --frames 900 --outdir <thư mục>
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PIPE = ROOT / "training" / "layer1_pipeline_v2"
sys.path.insert(0, str(PIPE))

import render  # noqa: E402
from lanes import DRIVABLE_ALT, DRIVABLE_DIRECT, LANE_MARKING  # noqa: E402

# BGR, khớp token của landing: --signal (xanh) và --state-alert (đỏ)
SIGNAL = (232, 122, 45)
ALERT = (60, 60, 235)
DIM = (150, 150, 150)

render.MASK_COLORS = {
    DRIVABLE_DIRECT: SIGNAL,
    DRIVABLE_ALT: DIM,
    LANE_MARKING: ALERT,
}
render.CLASS_COLORS = {k: SIGNAL for k in render.CLASS_COLORS}
render.SIGN_COLOR = ALERT
render.LANE_LEFT_COLOR = SIGNAL
render.LANE_RIGHT_COLOR = SIGNAL
render.CORRIDOR_COLOR = SIGNAL
render.draw_hud = lambda *a, **k: None  # panel đen sẽ phá bố cục trang
# Bỏ nhãn chữ trên hộp: chúng in ra "12.4m", mà landing cố ý không hiển thị
# khoảng cách như một phép đo. Bỏ nhãn giữ đúng ranh giới đó, và cũng gỡ được
# các thanh nền đặc chạy ngang khung.
render._label = lambda *a, **k: None
_draw_mask = render.draw_mask
render.draw_mask = lambda frame, mask, alpha=0.20: _draw_mask(frame, mask, alpha)

import run_pipeline  # noqa: E402

if __name__ == "__main__":
    if "--source" not in sys.argv:
        sys.argv += ["--source", str(ROOT / "web_demo" / "media" / "test_video3.mp4")]
    run_pipeline.main()
