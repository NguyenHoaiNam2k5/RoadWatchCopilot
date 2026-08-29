"""Tầng 2 — bám vết đa mục tiêu kiểu ByteTrack, thuần numpy.

Vì sao tự viết thay vì dùng `ultralytics.trackers`: bản sẵn cần `lap`, mà `lap`
lẫn `scipy` đều không có trong python3.14 và `pip` bị PEP 668 chặn. Bản này không
phụ thuộc gì ngoài numpy — cũng hợp kiến trúc, vì `ARCHITECTURE.md` giao Tầng 2
cho C++ và một bản tham chiếu thuần numpy dễ port hơn nhiều.

VẤN ĐỀ CẦN TRỊ (đo trên 300 khung `test_video3.mp4`, model `detection_bdd7_ep18`):

    vật gần   (>90px)   nhấp nháy   5.5%
    vật trung (40-90px) nhấp nháy  26.7%
    vật XA    (<40px)   nhấp nháy  31.6%   <- gần 1/3 biến mất ngay khung sau

"Nhấp nháy" = detection ở khung N không tìm được đối ứng (cùng class, IoU > 0.5)
ở khung N+1. Nguyên nhân KHÔNG phải model kém: model thật sự thấy vật ở conf 0.26
khung này rồi 0.24 khung sau. Lỗi là ta bắt nó ra **quyết định cứng trên từng
khung hình độc lập**. Đặt ngưỡng ở đâu cũng sẽ có vật nằm sát ngưỡng đó.

BA CƠ CHẾ, theo đúng thứ tự đóng góp:

  1. Liên kết hai tầng (ý tưởng cốt lõi của ByteTrack)
     Tầng 1 ghép track với detection ĐIỂM CAO.
     Tầng 2 lấy chính những detection ĐIỂM THẤP thường bị vứt (0.1-0.45) để nuôi
     các track ĐÃ tồn tại — không sinh track mới từ chúng.
     Xe tụt conf 0.15 vẫn giữ được track thay vì biến mất.

  2. Kalman + coasting
     Mất dấu thật (bị xe khác che) thì vẫn dự đoán vị trí và tiếp tục xuất box
     thêm `max_age` khung. Cũng làm mượt toạ độ, trị box rung.

  3. Xác nhận track (`min_hits`)
     Phải thấy đủ số khung mới cho hiển thị -> diệt nhiễu một khung.

Nghịch lý phải nhớ: có tracker rồi thì nên **HẠ** `conf` của detector xuống ~0.10,
không phải nâng. Lọc theo *thời gian* tốt hơn lọc theo *ngưỡng* vì nó không hy sinh
vật ở xa — mà xe ở xa đúng là thứ TTC cần thấy sớm nhất.
"""

from __future__ import annotations

import numpy as np

NDIM = 4    # phần đo được của trạng thái: [cx, cy, w, h]


def iou_matrix(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """IoU giữa mọi cặp (a[i], b[j]). a, b dạng xyxy."""
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)), dtype=np.float32)
    x1 = np.maximum(a[:, None, 0], b[None, :, 0])
    y1 = np.maximum(a[:, None, 1], b[None, :, 1])
    x2 = np.minimum(a[:, None, 2], b[None, :, 2])
    y2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    ar = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    br = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return (inter / np.clip(ar[:, None] + br[None, :] - inter, 1e-9, None)).astype(np.float32)


def greedy_match(score: np.ndarray, thresh: float) -> list[tuple[int, int]]:
    """Ghép tham lam theo điểm giảm dần.

    Không dùng Hungarian vì nó cần `lap`/`scipy`. Với vài chục hộp mỗi khung,
    chênh lệch so với tham lam không đáng kể — xung đột chỉ xảy ra khi hai vật
    cùng class chồng lấn mạnh, và lúc đó cả hai cách đều mơ hồ như nhau.
    """
    pairs: list[tuple[int, int]] = []
    if score.size == 0:
        return pairs
    s = score.copy()
    while True:
        i, j = np.unravel_index(np.argmax(s), s.shape)
        if s[i, j] < thresh:
            break
        pairs.append((int(i), int(j)))
        s[i, :] = -1.0
        s[:, j] = -1.0
    return pairs


class _Track:
    """Một mục tiêu, với Kalman vận tốc hằng trên [cx, cy, w, h]."""

    _next_id = 1

    def __init__(self, box: np.ndarray, conf: float, cls_name: str) -> None:
        self.id = _Track._next_id
        _Track._next_id += 1
        self.cls_name = cls_name
        self.conf = conf
        self.hits = 1
        self.age = 0            # số khung liên tiếp KHÔNG khớp được
        self.total = 1
        self.confirmed = False

        cx, cy, w, h = self._to_z(box)
        self.x = np.array([cx, cy, w, h, 0.0, 0.0, 0.0, 0.0], dtype=np.float64)
        # Vận tốc chưa biết gì -> phương sai rất lớn; vị trí thì vừa đo được.
        self.P = np.diag([10.0, 10.0, 10.0, 10.0, 1e4, 1e4, 1e4, 1e4])

        self.F = np.eye(8)
        self.F[:NDIM, NDIM:] = np.eye(NDIM)
        self.H = np.zeros((NDIM, 8))
        self.H[:, :NDIM] = np.eye(NDIM)
        # Nhiễu quá trình thấp: camera hành trình gắn cố định nên chuyển động
        # trong ảnh trơn, không giật.
        self.Q = np.diag([1.0, 1.0, 1.0, 1.0, 0.01, 0.01, 0.01, 0.01])
        # w, h đo nhiễu hơn cx, cy nhiều — biên hộp co giãn mạnh hơn tâm hộp.
        self.R = np.diag([1.0, 1.0, 10.0, 10.0])

    @staticmethod
    def _to_z(box: np.ndarray) -> np.ndarray:
        x1, y1, x2, y2 = box
        return np.array([(x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1])

    def to_box(self) -> np.ndarray:
        cx, cy, w, h = self.x[:NDIM]
        w = max(float(w), 1.0)
        h = max(float(h), 1.0)
        return np.array([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2])

    def predict(self) -> None:
        self.x = self.F @ self.x
        self.P = self.F @ self.P @ self.F.T + self.Q
        self.age += 1

    def update(self, box: np.ndarray, conf: float) -> None:
        z = self._to_z(box)
        y = z - self.H @ self.x
        S = self.H @ self.P @ self.H.T + self.R
        K = self.P @ self.H.T @ np.linalg.inv(S)
        self.x = self.x + K @ y
        self.P = (np.eye(8) - K @ self.H) @ self.P
        self.conf = conf
        self.hits += 1
        self.total += 1
        self.age = 0


class ByteTracker:
    """Bám vết hai tầng. Gọi `update()` đúng một lần mỗi khung hình.

    Ngưỡng mặc định theo phân tích ở `all_report/temporal_stability.md`.
    """

    def __init__(self, high_thresh: float = 0.45, low_thresh: float = 0.10,
                 match_high: float = 0.25, match_low: float = 0.20,
                 min_hits: int = 2, max_age: int = 30) -> None:
        self.high_thresh = high_thresh
        self.low_thresh = low_thresh
        self.match_high = match_high
        self.match_low = match_low
        self.min_hits = min_hits
        self.max_age = max_age
        self.tracks: list[_Track] = []

    def _match(self, tracks: list[_Track], dets: list[tuple], thresh: float):
        """Ghép theo IoU, CHỈ trong cùng class."""
        if not tracks or not dets:
            return [], list(range(len(tracks))), list(range(len(dets)))
        t_boxes = np.array([t.to_box() for t in tracks])
        d_boxes = np.array([d[2] for d in dets])
        score = iou_matrix(t_boxes, d_boxes)
        # Khác class thì cấm ghép: một chiếc xe không được thừa kế track của người.
        for i, t in enumerate(tracks):
            for j, d in enumerate(dets):
                if t.cls_name != d[0]:
                    score[i, j] = -1.0
        pairs = greedy_match(score, thresh)
        mt = {i for i, _ in pairs}
        md = {j for _, j in pairs}
        return (pairs, [i for i in range(len(tracks)) if i not in mt],
                [j for j in range(len(dets)) if j not in md])

    def update(self, detections: list[tuple[str, float, list[float]]]) -> list[dict]:
        """detections = [(class_name, conf, [x1,y1,x2,y2]), ...] của MỘT khung.

        Trả về các track đã xác nhận. Cờ `coasted` = khung này không có detection
        nào khớp, box đang là **dự đoán của Kalman**.
        """
        for t in self.tracks:
            t.predict()

        dets = [(c, p, np.asarray(b, dtype=np.float64)) for c, p, b in detections
                if p >= self.low_thresh]
        high = [d for d in dets if d[1] >= self.high_thresh]
        low = [d for d in dets if d[1] < self.high_thresh]

        # ── Tầng 1: mọi track ghép với detection ĐIỂM CAO ────────────────────
        pairs, un_t, un_d_high = self._match(self.tracks, high, self.match_high)
        for i, j in pairs:
            self.tracks[i].update(high[j][2], high[j][1])

        # ── Tầng 2: track CÒN LẠI ghép với detection ĐIỂM THẤP ───────────────
        # Đây là điểm mấu chốt của ByteTrack. Những hộp này quá yếu để sinh track
        # mới, nhưng thừa sức chứng minh một track đã có vẫn còn đó — và đúng
        # chúng là thứ cứu 31.6% vật ở xa khỏi biến mất.
        rest = [self.tracks[i] for i in un_t]
        pairs2, un_t2, _ = self._match(rest, low, self.match_low)
        for i, j in pairs2:
            rest[i].update(low[j][2], low[j][1])
        still_lost = [rest[i] for i in un_t2]

        # Detection điểm cao chưa ghép -> track mới, ở trạng thái tạm.
        for j in un_d_high:
            c, p, b = high[j]
            self.tracks.append(_Track(b, p, c))

        # Track quá hạn thì bỏ. Track TẠM mà trượt một khung cũng bỏ ngay: nó
        # nhiều khả năng là nhiễu, giữ lại chỉ sinh ra box ma.
        lost_ids = {id(t) for t in still_lost}
        self.tracks = [t for t in self.tracks
                       if t.age <= self.max_age and not (id(t) in lost_ids and not t.confirmed)]

        out = []
        for t in self.tracks:
            if t.hits >= self.min_hits:
                t.confirmed = True
            if not t.confirmed:
                continue
            out.append({
                "track_id": t.id,
                "class_name": t.cls_name,
                "confidence": round(float(t.conf), 4),
                "bbox": [round(float(v), 1) for v in t.to_box()],
                "hits": t.total,
                "coasted": t.age > 0,
                "coast_age": t.age,
            })
        return out
