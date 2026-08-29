# Ổn định Thời gian — Vì sao bounding box nhấp nháy và cách khắc phục

**Ngày:** 28/08/2026 · **Model đo:** `BEST_detection_bdd7_ep18.pt` · **Video:** `data/test/test_video3.mp4`

---

## 1. Hiện tượng

Bounding box hiện rồi biến mất liên tục giữa các khung hình, box rung lắc quanh
vật thể đứng yên.

## 2. Nguyên nhân

Model đang chạy **per-frame, không có trí nhớ thời gian**. Mỗi khung hình được xử
lý độc lập hoàn toàn. Vật thể nằm sát ngưỡng confidence sẽ nhảy qua nhảy lại —
frame này 0.26 (hiện), frame sau 0.24 (biến mất).

Nặng nhất với: vật thể ở xa, bị che một phần, nhoè chuyển động, hoặc thay đổi ánh sáng.

## 3. Số đo thực tế

450 frame đầu của `test_video3.mp4`, imgsz 960. "Tỉ lệ nhấp nháy" = phần trăm
detection ở frame N **không** tìm được vật thể tương ứng (cùng class, IoU > 0.5) ở
frame N+1.

| Cấu hình | Det/frame | Std | **Tỉ lệ nhấp nháy** |
|---|---:|---:|---:|
| conf 0.25 | 4.78 | 1.39 | **6.7%** |
| conf 0.45 | 4.04 | 1.00 | **4.0%** |

Nâng `conf` từ 0.25 lên 0.45 giảm nhấp nháy gần **40%** — nhưng mất **15% số
detection** (4.78 → 4.04), trong đó có vật thể thật ở xa.

---

## 4. Bốn cách khắc phục, xếp theo hiệu quả

### ① ByteTrack — lời giải chính

Kiến trúc dự án **đã có sẵn chỗ cho nó**: `docs/ARCHITECTURE.md` mục Tầng 2 ghi rõ
*"ByteTrack — gán định danh duy nhất để nội suy và bám sát quỹ đạo qua chuỗi khung
hình"*. Chỉ là **chưa đấu nối**.

Điểm mấu chốt của ByteTrack đúng là để trị bệnh này: nó **liên kết hai tầng**.
Tầng một dùng detection điểm cao; tầng hai dùng **detection điểm thấp** (0.1–0.25)
mà bình thường bị vứt bỏ, để duy trì track đã tồn tại. Một chiếc xe tụt xuống conf
0.15 vẫn giữ được track thay vì biến mất.

Kèm theo, ByteTrack có sẵn **Kalman filter** làm mượt toạ độ box — trị luôn chuyện
box rung.

Tham số trong `ultralytics/cfg/trackers/bytetrack.yaml`:

| Tham số | Mặc định | Ảnh hưởng tới nhấp nháy |
|---|---|---|
| `track_buffer` | 30 | **Quan trọng nhất** — số frame giữ track khi mất dấu. 30 = 1 giây ở 30 FPS. Nâng 45–60 để vượt đoạn bị che dài |
| `track_low_thresh` | 0.1 | Ngưỡng liên kết tầng hai. Hạ 0.05 để cứu thêm detection yếu |
| `new_track_thresh` | 0.25 | Ngưỡng sinh track mới. **Nâng** để bớt track rác |
| `match_thresh` | 0.8 | Ngưỡng IoU khi ghép. Hạ nhẹ nếu vật thể di chuyển nhanh |

### ② Ngưỡng kép (hysteresis)

Ngưỡng cao để **bắt đầu** hiển thị, ngưỡng thấp hơn để **giữ**. Ví dụ hiện khi
conf ≥ 0.45, giữ đến khi tụt dưới 0.20. Nguyên lý Schmitt trigger — thực chất là
thứ ByteTrack đã làm sẵn.

### ③ Nghịch lý: có tracker thì nên HẠ conf, không phải nâng

Khi đã có tracker, làm ngược lại trực giác: **hạ conf xuống 0.20–0.25 và để tracker
lọc nhiễu bằng tính liên tục thời gian**. Vật thể thật tồn tại qua nhiều frame;
nhiễu thì không.

Lọc theo **thời gian** tốt hơn lọc theo **ngưỡng**, vì nó không hy sinh vật thể ở
xa. Với ADAS điều này quan trọng: xe ở xa chính là thứ TTC cần phát hiện sớm nhất.

> ⚠️ Lưu ý phân biệt: ngưỡng `conf = 0.6` khuyến nghị cho **`sign_traffic_yolo26s`**
> là chuyện khác. Biển báo tĩnh, không cần tracking, và false positive ở đó (bắt vào
> lan can, mái nhà) là cảnh báo sai gửi thẳng tới tài xế. Hai model, hai logic ngưỡng
> khác nhau.

### ④ Phần còn lại là chất lượng model

Cả ba class đèn có mAP50-95 thấp (0.166–0.294) trong khi mAP50 khá hơn nhiều —
nghĩa là **box khoanh lệch**. Box lệch làm IoU giữa hai frame liên tiếp giảm,
khiến tracker khó ghép. Training tốt hơn sẽ gián tiếp cải thiện độ ổn định.

---

## 5. Trở ngại kỹ thuật khi triển khai

ByteTrack cần gói `lap` (giải bài toán gán tuyến tính). Máy local bị chặn bởi
PEP 668 (`externally-managed-environment`) — cả `pip install --user` lẫn cài thẳng
đều thất bại.

Ba đường:

```bash
sudo apt install python3-lap                                    # sạch nhất
/usr/bin/python3.14 -m pip install --user --break-system-packages lap
# hoặc tạo venv riêng có đủ ultralytics + lap
```

Ultralytics 8.4.129 có sẵn 6 tracker: `bytetrack`, `botsort`, `deepocsort`,
`fasttrack`, `ocsort`, `tracktrack`. Mặc định là `tracktrack.yaml`.

---

## 6. Kết luận

**Đừng cố sửa nhấp nháy bằng cách chỉnh model hay ngưỡng.** Đây là vấn đề **kiến
trúc**, và lời giải đã nằm trong thiết kế Tầng 2 từ đầu. Detection per-frame về
bản chất không thể ổn định theo thời gian — nó không có thông tin để làm việc đó.

Việc cần làm: cài `lap`, bật `model.track(tracker="bytetrack.yaml", persist=True)`
trong `predict.py`, rồi đo lại tỉ lệ nhấp nháy để xác nhận.

---

## 6. ĐÃ TRIỂN KHAI — 28/08/2026

ByteTrack đã đấu nối trong [`training/layer1_pipeline/tracking.py`](../layer1_pipeline/tracking.py).
Mục ① ở trên không còn là đề xuất.

**Tự viết, không dùng `ultralytics.trackers`:** bản sẵn cần `lap`, mà `lap` lẫn
`scipy` đều không có trong python3.14 và `pip` bị PEP 668 chặn. Bản thuần numpy
cũng hợp kiến trúc hơn — `ARCHITECTURE.md` giao Tầng 2 cho C++, và không phụ thuộc
gì thì dễ port. Ghép cặp dùng **tham lam theo IoU** thay cho Hungarian: với vài
chục hộp mỗi khung, chênh lệch không đáng kể.

### Kết quả (300 khung `test_video3.mp4` từ frame 1200)

| nhóm | số track | tuổi thọ TB | track sống ≤3 khung | track có lỗ hổng |
|---|---:|---:|---:|---:|
| gần (>90px) | 11 | 110.5 khung | **0%** | 0 |
| trung (40–90px) | 22 | 65.7 | **0%** | 0 |
| xa (<40px) | 29 | 71.1 | **0%** | 0 |
| tất cả | **62** | **76.2** | **0%** | **0** |

### ⚠️ Sửa lại phương pháp đo ở mục 3

Tỉ lệ nhấp nháy theo kiểu *"detection ở khung N có tìm được hộp cùng class với
IoU > 0.5 ở khung N+1 không"* — kể cả con số 6.7% ở mục 3 — **không dùng được để
đánh giá tracker, và thiên vị nặng với vật nhỏ**: hộp 20 px dịch 8 px đã tụt IoU
xuống ~0.4 dù bám hoàn hảo. Đo lại bằng thước đo này sau khi bật tracker vẫn ra
31.3% cho vật xa, trong khi thực tế **không track nào đứt**.

**Thước đo đúng khi đã có tracker là tuổi thọ và tính liên tục của track**, không
phải IoU giữa hai khung liền kề.

### Tham số chốt, và vì sao khác mặc định ByteTrack

| `max_age` | `min_hits` | track | tuổi TB | ≤3 khung | hộp/khung | **coasting** |
|---:|---:|---:|---:|---:|---:|---:|
| 8 | 3 | 62 | 69.0 | 0% | 14.3 | 17.6% |
| **15** | **3** | **62** | **76.2** | **0%** | **15.7** | **25.1%** |
| 30 *(mặc định ByteTrack)* | 3 | 62 | 90.8 | 0% | 18.8 | 36.7% |

Số track và tỉ lệ track ngắn **không đổi ở cả ba mức** — chống nhấp nháy đã xong ở
mọi cấu hình. `max_age` chỉ mua thêm **thời gian coasting**, tức hộp Kalman đoán
chứ không phải quan sát thật. Trong ADAS một hộp ma trụ lại 1 giây có thể kích FCW
giả, nên chọn 15 (0.5 s).

### Chi phí và ngân sách

**0.398 ms/khung** CPU desktop (p95 0.551), ~0.8 ms quy đổi Orin NX — chiếm **27%**
của 3.0 ms mà bảng ngân sách đã dành cho *"ByteTrack + TTC + Tầng 3"*. Dòng ngân
sách đó giờ có số đo thật cho phần ByteTrack; TTC và Tầng 3 còn ~2.2 ms.

### Còn lại

TTC vẫn **chưa làm được**: nó cần chiều sâu theo mét đáng tin, tức cần **hiệu
chuẩn intrinsics camera**. Bám vết thì không cần hiệu chuẩn nên làm được ngay —
đó là lý do hai việc này tách rời được.
