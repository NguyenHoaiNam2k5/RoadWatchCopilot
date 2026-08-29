"""Mặt nạ semantic 4 class → hình học làn đường (`Lanes` trong contracts.py).

`sem_yolo26s` xuất mặt nạ pixel; Tầng 2 cần **đường cong**. Module này bắc cầu
giữa hai thứ đó.

Chiến lược hai nguồn, và lý do:

  1. Ưu tiên `lane_marking` (class 3) — đúng thứ ta muốn, nhưng IoU chỉ 0.2868.
     Đo sâu cho thấy model *tìm đúng chỗ* (recall 0.5341) nhưng vẽ dày 1.35×.
     Nghĩa là: dùng được để định vị, không dùng được để đo bề rộng.
  2. Khi hàng nào không có vạch, lấy **mép của `drivable_direct`** (class 1,
     IoU 0.7312). "Làn của tôi kết thúc ở đây" là ranh giới làn kể cả khi vạch
     bị mờ, bị xe che, hay đường không kẻ vạch — trường hợp rất phổ biến ở
     Việt Nam.

Nguồn 2 chính xác hơn nguồn 1 về IoU, nhưng nguồn 1 mới là ngữ nghĩa đúng khi
nó có mặt. Tỉ lệ dùng từng nguồn được ghi vào báo cáo để kiểm chứng.
"""

from __future__ import annotations

from collections import deque

import numpy as np

BACKGROUND, DRIVABLE_DIRECT, DRIVABLE_ALT, LANE_MARKING = 0, 1, 2, 3

# ⚠️ Ở BẢN v2 nguồn mặt nạ là YOLOPv2, và nó KHÔNG có class 2. YOLOPv2 chỉ có một
# class drivable duy nhất, không tách "làn của tôi" (`drivable_direct`) với "làn
# chuyển sang được" (`drivable_alternative`).
#
# Hệ quả cụ thể: ở v1, class 1 là **làn ego** nên mép của nó là một tiên nghiệm
# tốt cho biên làn. Ở v2, class 1 là **cả mặt đường**, nên mép của nó thường là
# mép đường chứ không phải biên làn — nhánh dự phòng "edge" yếu đi rõ rệt. Bù lại
# nhánh vạch kẻ của YOLOPv2 tốt hơn hẳn, nên gánh nặng chuyển sang vạch kẻ.
#
# Cut-in Detection ở Tầng 2 cần đúng phân biệt direct/alternative đó — đây là
# mất mát thật của v2, ghi rõ trong README.

MIN_EGO_PIXELS = 12   # số pixel drivable tối thiểu trên một hàng để hàng đó có nghĩa
MIN_RUN = 2           # bề rộng tối thiểu (px) của một vệt vạch kẻ, để loại nhiễu lẻ

# Bề rộng làn thật, dùng cho tiên nghiệm phối cảnh và cho cổng hợp lý.
# Làn đô thị Việt Nam khoảng 3.0–3.5 m; biên rộng để bao cả đường ngoại ô.
LANE_WIDTH_M = 3.5
LANE_WIDTH_MIN_M = 2.2
LANE_WIDTH_MAX_M = 5.5

# Cửa sổ bám: sau khi đã tự khởi động từ hàng đáy, biên ở hàng kế tiếp chỉ được
# lệch khỏi vị trí dự đoán trong khoảng này (theo tỉ lệ nửa bề rộng dự đoán).
TRACK_TOL = 0.55
# Khởi động ở hàng đáy: chấp nhận nửa bề rộng trong khoảng này so với ảnh.
BOOT_MIN_HALF_FRAC, BOOT_MAX_HALF_FRAC = 0.06, 0.60
# Vạch kẻ thật, nhìn theo phối cảnh, gần THẲNG ĐỨNG — một hàng quét cắt qua nó
# chỉ cho vệt ngắn. Vệt dài hàng trăm pixel là dương tính giả nằm ngang (model
# hay gán nhãn vạch kẻ cho rìa xa của vùng chạy được). Ngưỡng theo nửa bề rộng
# làn nên tự co giãn theo phối cảnh.
MAX_MARK_RUN_FRAC = 0.35

MIN_BANDS = 6         # số dải tối thiểu bắt được để dám khớp
MIN_MARKING_BAND_FRAC = 0.25


def _runs(row: np.ndarray, min_len: int) -> list[tuple[int, int]]:
    """Các đoạn True liên tiếp trong một hàng boolean, trả về (đầu, cuối) bao gồm."""
    idx = np.flatnonzero(np.diff(np.concatenate(([0], row.view(np.int8), [0]))))
    return [(int(a), int(b) - 1) for a, b in zip(idx[::2], idx[1::2]) if b - a >= min_len]


def ego_top_row(mask: np.ndarray) -> int:
    """Hàng cao nhất còn thấy `drivable_direct` — điểm bắt đầu lấy mẫu làn ego."""
    counts = (mask == DRIVABLE_DIRECT).sum(axis=1)
    rows = np.flatnonzero(counts > MIN_EGO_PIXELS)
    return int(rows[0]) if rows.size else mask.shape[0] // 2


def _vanishing_y(ys_l, xs_l, ys_r, xs_r, height: int) -> float | None:
    """Giao điểm của hai biên làn — điểm tụ, tức đường chân trời.

    Đây là cách đúng để lấy đường chân trời, và nó KHÔNG dùng được hàng trên
    cùng của mặt nạ: trong dòng xe dày đặc mặt đường phía xa bị che sạch, nên
    hàng trên cùng của mặt nạ tụt thấp hơn cả đáy bbox của xe ở xa — xe hoá ra "bay
    trên" mặt đường. Hai biên làn thì vẫn hội tụ về đúng điểm tụ kể cả khi chỉ
    quan sát được đoạn gần.

    Khớp bậc 1 chứ không bậc 2: ngoại suy một parabol ra ngoài vùng dữ liệu là
    cách nhanh nhất để nhận một điểm tụ vô nghĩa.
    """
    if len(ys_l) < 3 or len(ys_r) < 3:
        return None
    try:
        (a_l, b_l) = np.polyfit(np.asarray(ys_l), np.asarray(xs_l), 1)
        (a_r, b_r) = np.polyfit(np.asarray(ys_r), np.asarray(xs_r), 1)
    except (np.linalg.LinAlgError, ValueError):
        return None
    denom = a_l - a_r
    if abs(denom) < 1e-6:
        return None                      # hai biên song song: đường thẳng, không có điểm tụ
    y_vp = float((b_r - b_l) / denom)
    return y_vp if 0.0 < y_vp < height else None


class HorizonTracker:
    """Ước lượng đường chân trời bền theo thời gian.

    Đường chân trời là **hằng số hình học của camera**, chỉ nhúc nhích theo độ
    chúi của xe. Ước lượng lại từ đầu mỗi khung hình là mời nhiễu do che khuất
    vào thẳng công thức chiều sâu. Lấy trung vị trên cửa sổ trượt: một chuỗi
    frame bị xe tải chắn không kéo nổi ước lượng đi.
    """

    def __init__(self, window: int = 60, fallback_ratio: float = 0.5) -> None:
        self.samples: deque[float] = deque(maxlen=window)
        self.fallback_ratio = fallback_ratio

    def update(self, candidate: float | None, height: int) -> float:
        if candidate is not None:
            self.samples.append(candidate)
        if self.samples:
            return float(np.median(self.samples))
        return height * self.fallback_ratio


def half_width_px(y: float, horizon: float, cam_height: float, lane_width_m: float) -> float:
    """Nửa bề rộng làn tại hàng y, tính bằng pixel, theo phối cảnh mặt phẳng.

    Từ Z ≈ f_y·H_cam/(y − y_horizon) và w_px ≈ f_x·W_làn/Z, hệ số tiêu cự triệt
    tiêu (giả định f_x ≈ f_y) và còn lại:

        w_px(y) ≈ (W_làn / H_cam) · (y − y_horizon)

    Tuyến tính theo khoảng cách tới đường chân trời, KHÔNG cần biết tiêu cự.
    Ở đáy khung hình, làn thật sự chiếm gần hết bề ngang ảnh — nên mọi cổng
    kiểu "làn không được rộng quá X% khung hình" đều sai về vật lý.
    """
    return max(8.0, 0.5 * (lane_width_m / cam_height) * max(y - horizon, 1.0))


def _pick(centres: list[float], lo: float, hi: float, target: float) -> float | None:
    """Ứng viên nằm trong [lo, hi] và gần `target` nhất."""
    cands = [c for c in centres if lo <= c <= hi]
    return min(cands, key=lambda c: abs(c - target)) if cands else None


def _run_containing(runs: list[tuple[int, int]], x: float) -> tuple[int, int] | None:
    for a, b in runs:
        if a <= x <= b:
            return a, b
    return None


def road_bottom_row(mask: np.ndarray) -> int:
    """Hàng thấp nhất còn thấy mặt đường — mép trên của nắp capo.

    Camera hành trình luôn thấy một dải capo ở đáy khung hình. Quét xuống tận
    `h-1` là quét vào capo: không có mặt đường nên không dải nào bắt được, rồi
    phần khớp bị ngoại suy vào đúng vùng rỗng đó.
    """
    rows = np.flatnonzero(((mask == DRIVABLE_DIRECT) | (mask == DRIVABLE_ALT)).sum(axis=1) > MIN_EGO_PIXELS)
    return int(rows[-1]) if rows.size else mask.shape[0] - 3


def _mark_centres(row: np.ndarray, max_run: float) -> list[float]:
    """Tâm các vệt vạch kẻ trên một hàng, đã loại vệt quá dài.

    Vạch kẻ thật gần thẳng đứng nên hàng quét cắt qua chỉ cho vệt ngắn. Vệt dài
    là dương tính giả nằm ngang — `sem_yolo26s` hay gán `lane_marking` cho rìa
    xa của vùng chạy được, tạo một dải ngang vắt hết bề ngang ảnh.
    """
    return [(a + b) / 2.0 for a, b in _runs(row, MIN_RUN) if (b - a) <= max_run]


def trace(mask: np.ndarray, horizon: float, cx_seed: float | None = None,
          cam_height: float = 1.30, lane_width_m: float = LANE_WIDTH_M,
          n_bands: int = 28) -> dict:
    """Bám làn ego từ dưới lên. Tâm làn lấy từ khung trước, bề rộng từ hình học.

    Tách đôi hai đại lượng là điểm mấu chốt, và nó rút ra từ đo đạc:

    * **Tâm làn** trôi chậm và liên tục giữa các khung → seed từ khung trước.
      Neo cứng vào `w/2` là sai: đo được tâm làn lệch trục ảnh ~108px, đủ đẩy
      biên phải ra ngoài cửa sổ tìm kiếm.
    * **Bề rộng** thì KHÔNG được seed. Cho nó tự cập nhật từ khung trước tạo
      vòng tự củng cố: một khung ước lượng rộng quá sẽ mở rộng cửa sổ, bắt phải
      mép làn bên cạnh, rồi lại càng rộng hơn. Đo được là bề rộng trung vị trôi
      từ 4.1m lên 7.5m. Tiên nghiệm hình học tuy thô nhưng **đứng yên**.

    Vạch kẻ là nguồn chính; mép `drivable_direct` chỉ đắp vào biên còn thiếu và
    chỉ khi nằm trong cửa sổ bám.
    """
    h, w = mask.shape
    ego_top = ego_top_row(mask)
    y_top = min(h - 3, ego_top + int(0.05 * (h - ego_top)))
    y_bot = road_bottom_row(mask)
    if y_bot - y_top < 30:
        return {"ys": [], "xl": [], "xr": [], "sources": {}, "skips": {"dai duong qua ngan": 1}}

    cx = cx_seed if cx_seed is not None else w / 2.0
    ys: list[float] = []
    xl: list[float] = []
    xr: list[float] = []
    sources: dict[str, int] = {}
    skips: dict[str, int] = {}

    for y in np.linspace(y_bot, y_top, n_bands):
        row = int(y)
        half = half_width_px(y, horizon, cam_height, lane_width_m)
        tol = TRACK_TOL * half
        centres = _mark_centres(mask[row] == LANE_MARKING, MAX_MARK_RUN_FRAC * half)

        left = _pick(centres, cx - half - tol, cx - half + tol, cx - half)
        right = _pick(centres, cx + half - tol, cx + half + tol, cx + half)
        src_l = "marking" if left is not None else "edge"
        src_r = "marking" if right is not None else "edge"

        # Vạch kẻ recall chỉ 0.53 — bắt buộc cả hai biên là vạch thật thì mất 93%
        # số dải. Mép `drivable_direct` (IoU 0.73) đắp vào biên thiếu, NHƯNG chỉ
        # trong cửa sổ bám: ngoài cửa sổ nghĩa là mặt đường còn kéo sang làn khác.
        if left is None or right is None:
            run = _run_containing(_runs(mask[row] == DRIVABLE_DIRECT, MIN_EGO_PIXELS), cx)
            if run is not None:
                a, b = run
                if left is None and abs(a - (cx - half)) <= tol:
                    left = float(a)
                if right is None and abs(b - (cx + half)) <= tol:
                    right = float(b)

        if left is None or right is None:
            key = "thieu ca hai bien" if (left is None and right is None) else "thieu mot bien"
            skips[key] = skips.get(key, 0) + 1
            continue      # KHÔNG dịch tâm: bám theo tín hiệu một phía là trượt sang làn bên

        ys.append(float(y))
        xl.append(left)
        xr.append(right)
        k = f"{src_l}/{src_r}"
        sources[k] = sources.get(k, 0) + 1
        cx = (left + right) / 2.0        # bám theo đường cong, KHÔNG cập nhật bề rộng

    order = np.argsort(ys)
    return {"ys": [ys[i] for i in order], "xl": [xl[i] for i in order],
            "xr": [xr[i] for i in order], "sources": sources, "skips": skips}


def _fit_pair(ys: list[float], xs_l: list[float], xs_r: list[float],
              out_ys: np.ndarray) -> tuple[list[list[float]], list[list[float]]] | tuple[None, None]:
    """Khớp TÂM LÀN và NỬA BỀ RỘNG, không khớp hai biên độc lập.

    Khớp độc lập thì không có gì ngăn hai đường cắt nhau — và thực tế chúng cắt
    nhau ở gần như mọi khung hình, vì hàng trên cùng bao giờ cũng nhiễu nhất.
    Tham số hoá theo (tâm, nửa rộng) làm việc cắt nhau thành BẤT KHẢ THI về mặt
    cấu trúc, chỉ cần giữ nửa rộng dương.

    Đây cũng đúng là hai đại lượng Tầng 2 cần: LDW đo **độ lệch tâm xe so với
    tâm làn**, chứ không đo từng biên riêng lẻ.

    Khớp theo y chứ không theo x: làn là hàm một-một theo y trong ảnh phối cảnh,
    theo x thì không (làn gần như thẳng đứng ở gần mũi xe). Bề rộng khớp bậc 1
    dù tâm khớp bậc 2 — bậc 2 cho bề rộng hay phình ra ở hai đầu dữ liệu.
    """
    if len(ys) < 3:
        return None, None
    y = np.asarray(ys, dtype=float)
    centre = (np.asarray(xs_l) + np.asarray(xs_r)) / 2.0
    half = (np.asarray(xs_r) - np.asarray(xs_l)) / 2.0
    deg = 2 if len(ys) >= 6 else 1
    try:
        c = np.polyval(np.polyfit(y, centre, deg), out_ys)
        w = np.polyval(np.polyfit(y, half, 1), out_ys)
    except (np.linalg.LinAlgError, ValueError):
        return None, None
    w = np.maximum(w, 2.0)

    def pack(xs: np.ndarray) -> list[list[float]]:
        return [[round(float(x), 1), round(float(yy), 1)] for x, yy in zip(xs, out_ys)]

    return pack(c - w), pack(c + w)


def estimate_lane_width_m(ys: list[float], xl: list[float], xr: list[float],
                          horizon: float, cam_height: float) -> float | None:
    """Suy ngược bề rộng làn ra MÉT từ độ dốc của bề rộng pixel theo y.

    Đảo lại `half_width_px`: bề rộng pixel tăng tuyến tính theo (y − y_horizon)
    với hệ số góc chính là W_làn / H_cam. Khớp hệ số góc đó rồi nhân H_cam là ra
    bề rộng thật.

    Đây là cổng hợp lý đúng bản chất, thay cho ngưỡng "% khung hình": nó hỏi
    *"cặp biên này có tả một làn xe rộng bao nhiêu mét?"* — một con số người đọc
    được và kiểm tra được, không phụ thuộc độ phân giải hay góc camera.
    """
    if len(ys) < 3:
        return None
    dy = np.asarray(ys) - horizon
    wpx = np.asarray(xr) - np.asarray(xl)
    ok = dy > 1.0
    if ok.sum() < 3:
        return None
    # Khớp qua gốc toạ độ: bề rộng PHẢI bằng 0 tại đường chân trời.
    slope = float((dy[ok] * wpx[ok]).sum() / (dy[ok] ** 2).sum())
    return slope * cam_height


def _reject_reason(n_bands: int, marking_frac: float, width_m: float | None) -> str | None:
    """Vì sao cặp biên này KHÔNG phải một làn đường. `None` = hợp lệ.

    Trong ADAS, một làn sai tệ hơn hẳn không có làn — cùng lập luận đã dùng để
    chọn `conf = 0.6` cho model biển báo. Tầng 2 thà không có LDW còn hơn có LDW
    dựng đứng.
    """
    if n_bands < MIN_BANDS:
        return f"chi bat duoc {n_bands} dai (can >= {MIN_BANDS})"
    if width_m is None:
        return "khong uoc luong duoc be rong"
    if width_m > LANE_WIDTH_MAX_M:
        return f"lan rong {width_m:.1f}m — qua rong cho mot lan xe"
    if width_m < LANE_WIDTH_MIN_M:
        return f"lan hep {width_m:.1f}m — qua hep cho mot lan xe"
    if marking_frac < MIN_MARKING_BAND_FRAC:
        return "khong du vach ke that (chu yeu suy tu mep drivable)"
    return None


def _clamp(points: list[list[float]], width: int) -> list[list[float]]:
    return [[float(min(max(x, 0.0), width - 1.0)), y] for x, y in points]


def extract(mask: np.ndarray, horizon: float, cam_height: float = 1.30,
            lane_width_m: float = LANE_WIDTH_M, n_points: int = 16,
            cx_seed: float | None = None) -> dict:
    """Mặt nạ semantic → hai polyline biên làn, theo toạ độ pixel ảnh gốc.

    `horizon` lấy từ `HorizonTracker` (tức từ các khung hình TRƯỚC). Có vẻ vòng
    tròn — đường chân trời suy từ làn, làn lại cần đường chân trời — nhưng không
    phải: đường chân trời là hằng số hình học của camera, nên giá trị của khung
    trước dùng được cho khung này. Khung đầu tiên dùng giá trị dự phòng.
    """
    h, w = mask.shape
    t = trace(mask, horizon, cx_seed, cam_height, lane_width_m)
    ys, xl, xr = t["ys"], t["xl"], t["xr"]
    sources = t["sources"]
    n_marking = sum(n for src, n in sources.items() if "marking" in src)
    marking_frac = n_marking / max(len(ys), 1)
    width_m = estimate_lane_width_m(ys, xl, xr, horizon, cam_height)
    vanishing = _vanishing_y(ys, xl, ys, xr, h)

    # Seed cho khung sau: CHỈ tâm làn tại hàng thấp nhất bắt được, không seed
    # bề rộng (xem `trace` — seed bề rộng tạo vòng tự củng cố).
    new_seed = (xl[-1] + xr[-1]) / 2.0 if ys else None
    base = {"sources": sources, "n_bands_hit": len(ys), "vanishing_y": vanishing,
            "marking_frac": round(marking_frac, 2), "_seed": new_seed,
            "width_m": round(width_m, 2) if width_m is not None else None}

    reject = _reject_reason(len(ys), marking_frac, width_m)
    if reject:
        return {"left_lane": [], "right_lane": [], "reject": reject, **base}

    # Chỉ lấy mẫu lại TRONG khoảng y đã quan sát được — trải tới đáy ảnh là
    # ngoại suy vào vùng nắp capo, nơi không có mặt đường nên không dải nào
    # được lấy mẫu, và nửa bề rộng khớp bậc 1 sẽ phình ra vô hạn ở đó.
    out_ys = np.linspace(min(ys), max(ys), n_points)
    left, right = _fit_pair(ys, xl, xr, out_ys)
    if left is None:
        return {"left_lane": [], "right_lane": [], "reject": "khop that bai", **base}
    return {"left_lane": _clamp(left, w), "right_lane": _clamp(right, w),
            "reject": None, **base}


class LaneTracker:
    """Trạng thái làn qua các khung hình — seed, giữ tạm, và làm mượt.

    Vì sao cần: bản không trạng thái phải khởi động lại từ số 0 mỗi khung hình,
    và đo được là nó hỏng theo ba cách cùng lúc — tâm làn không nằm ở `w/2`,
    thang bề rộng khởi động sai rồi lan tiếp lên trên, và `lane_marking` chỉ có
    recall 0.53 nên nhiều khung mất biên hoàn toàn.

    Làn đường thì **liên tục**: khung trước là ước lượng tốt nhất cho khung này.
    Ba việc tracker làm:

      1. **Seed** — đưa (tâm, nửa bề rộng) của khung trước vào `trace`.
      2. **Giữ tạm** — khung hỏng vẫn trả về kết quả tốt gần nhất, tối đa
         `max_hold` khung. Xe không thể đổi làn trong 0.3 giây, nên một khung
         mất vạch không có nghĩa là mất làn. Hết hạn giữ thì trả rỗng — ở ngã
         tư thì đúng là KHÔNG có làn, và trả rỗng mới là câu trả lời đúng.
      3. **Làm mượt** — EMA trên toạ độ x của polyline, cắt rung giữa các khung.

    Trường `held` cho Tầng 2 biết khung này là đo thật hay đang giữ tạm.
    """

    def __init__(self, max_hold: int = 12, smooth: float = 0.6,
                 cam_height: float = 1.30) -> None:
        # seed chỉ là TÂM làn (float), không phải cặp (tâm, bề rộng).
        self.max_hold = max_hold
        self.smooth = smooth
        self.cam_height = cam_height
        self.horizon = HorizonTracker()
        self.seed: float | None = None
        self.last: dict | None = None
        self.age = 0

    def _blend(self, new: dict) -> dict:
        """EMA theo x, giữ nguyên lưới y — hai polyline luôn cùng bộ y."""
        prev = self.last
        if prev is None or not prev.get("left_lane"):
            return new
        a = self.smooth
        out = dict(new)
        for side in ("left_lane", "right_lane"):
            p, n = prev[side], new[side]
            if len(p) == len(n):
                out[side] = [[round(a * xn + (1 - a) * xp, 1), yn]
                             for (xp, _), (xn, yn) in zip(p, n)]
        return out

    def update(self, mask: np.ndarray) -> dict:
        h = mask.shape[0]
        horizon = self.horizon.update(None, h) if self.last is None and self.age == 0 \
            else self.horizon.update(self.last.get("vanishing_y") if self.last else None, h)

        res = extract(mask, horizon, cam_height=self.cam_height, cx_seed=self.seed)
        res["horizon"] = horizon

        if res["reject"] is None:
            self.age = 0
            self.seed = res.pop("_seed", None) or self.seed
            res = self._blend(res)
            res["held"] = False
            res["hold_age"] = 0
            self.last = res
            return res

        self.age += 1
        if self.last is not None and self.age <= self.max_hold:
            held = dict(self.last)
            held["held"] = True
            held["hold_age"] = self.age
            held["reject"] = res["reject"]      # vì sao khung NÀY hỏng
            # Xoá các trường ĐO ĐƯỢC của khung trước. Giữ lại chúng là báo cáo
            # một quan sát cũ như thể vừa đo lại — thống kê bề rộng sẽ đếm cùng
            # một giá trị nhiều lần và p05/p95 hẹp lại một cách giả tạo.
            held.update(n_bands_hit=0, marking_frac=0.0, width_m=None, sources={})
            return held

        # Hết hạn giữ: buông hẳn và khởi động lại từ đầu ở khung sau.
        self.seed = None
        self.last = None
        res["held"] = False
        res["hold_age"] = self.age
        return res
