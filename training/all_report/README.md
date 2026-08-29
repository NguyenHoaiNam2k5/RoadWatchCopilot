# RoadWatch Copilot — Tổng hợp Báo cáo Mô hình

**Cập nhật:** 28/08/2026 · **Phạm vi:** Tầng 1 (Perception) · **Phần cứng đích:** NVIDIA Jetson Orin NX

Thư mục này gom toàn bộ số đo và kết luận về các mô hình đã đánh giá cho Tầng 1.
Mỗi mô hình có một thư mục riêng trong `models/` kèm `README.md` và file JSON gốc.

---

## 1. Tóm tắt điều hành

Dự án đã **từ bỏ kiến trúc HydraNet tự dựng** (backbone đóng băng + head rời) và
chuyển sang **các mô hình YOLO26 tiêu chuẩn**. Quyết định dựa trên số đo, không
phải sở thích — xem [`models/legacy-hydranet/`](models/legacy-hydranet/).

| Mô hình | Nhiệm vụ | Trạng thái | Chỉ số chính |
|---|---|---|---|
| [`yolo26s-signs`](models/yolo26s-signs/) | Biển báo (27 class) | ✅ **Hoàn tất** (ep 28/100) | mAP50 **0.9436** · mAP50-95 **0.7117** |
| [**`detection_yolo26s`**](models/detection_yolo26s/) | Xe/người/đèn (7 class) | 🔄 **Đang train EC2** (ep 36/60) | mAP50 **0.6403** · mAP50-95 **0.3361** |
| [**`sem_yolo26s`**](models/sem_yolo26s/) | Drivable + vạch kẻ (4 class) | ✅ **Hoàn tất** (ep 13/25) | mIoU **0.6412** · pixAcc **0.9383** |
| [`yolo26s-detect`](models/yolo26s-detect/) | *(benchmark COCO gốc)* | Đối chứng | 6.11 ms |
| [`yolo26s-sem`](models/yolo26s-sem/) | *(benchmark Cityscapes gốc)* | Đối chứng | 5.57 ms |
| [`yolo26s-depth`](models/yolo26s-depth/) | Chiều sâu | Dùng được zero-shot | 6.58 ms |
| [`yolo12s-detect`](models/yolo12s-detect/) | Đối chứng | Baseline | 7.24 ms |
| [`yolopv2`](models/yolopv2/) | Làn + vùng chạy được | Đã chạy, có thể thay | — |
| [`legacy-hydranet`](models/legacy-hydranet/) | Head 2/3 cũ | ❌ **Bỏ** | Xem lý do |

**Tài liệu ngang:**

- [`temporal_stability.md`](temporal_stability.md) — vì sao bbox nhấp nháy và cách khắc phục (ByteTrack)
- [`../AWS_EC2_TRAINING_LOG.md`](../AWS_EC2_TRAINING_LOG.md) — **bàn giao bối cảnh cho người/AI tiếp quản**
- [`../LAYER1_MODEL_PLAN.md`](../LAYER1_MODEL_PLAN.md) — kế hoạch thi công 4 model

---

## 2. Ba kết luận quan trọng nhất

### 2.1. HydraNet hỏng, và bằng chứng nằm trong chính repo

Head 2 (đèn giao thông) train 17 giờ trên T4, chạy lên `test_video3.mp4` (5,402
frame) chỉ cho **238 detection, 100% là class `red`** — 0 vàng, 0 xanh, dù tập
train có `green` là class **nhiều nhất** (15,963 box). Đó là model collapse.

Cùng video, **YOLOv12s COCO nguyên bản không train gì** cho 395 traffic light chỉ
trong 70 giây đầu.

Nguyên nhân gốc: Ultralytics `BaseTrainer` **bật lại gradient** cho tham số nào
`requires_grad=False` mà không nằm trong `args.freeze` (`engine/trainer.py:352`).
Head 3 "thành công" (mAP50 0.815) thực chất vì backbone **không hề bị đóng băng** —
tức là phản chứng trực tiếp cho nguyên tắc số 1 của chiến lược HydraNet.

### 2.2. Gộp hay tách model: lý do là nhãn khuyết, không phải tốc độ

Số đo cho thấy tốc độ **ngang nhau**:

| Phương án | Chi phí/frame |
|---|---|
| Gộp 1 model @960, 30 Hz | 15.8 ms |
| Tách: detect@640 30Hz + biển@960 6Hz | 15.8 ms |

Lý do thật để tách: **BDD100k không gán nhãn biển báo** (dù ảnh có biển),
**TT100K không gán nhãn xe**. Train hợp nhất sẽ dạy model bỏ sót có hệ thống.

Ngược lại, **đèn giao thông NÊN gộp** vào detector phương tiện — BDD100k gán nhãn
cả hai trên cùng ảnh nên không có vấn đề nhãn khuyết.

### 2.3. Ngưỡng confidence 0.6 là bắt buộc khi triển khai

Hai video độc lập cho kết quả gần trùng khít:

| | test_video3 | test_video_01_hd |
|---|---:|---:|
| Tổng detection @conf 0.25 | 774 | 816 |
| Còn lại @conf ≥ 0.6 | 56% | 55% |
| Còn lại @conf ≥ 0.75 | 41% | 36% |

Detection đúng nằm ở conf **0.67–0.97**; false positive nằm ở **0.26–0.50**. Hai
phân bố gần như không chồng lấn. Ở conf 0.6, các lỗi nguy hiểm biến mất hoàn toàn
(`height_limit` bắt vào lan can, `w_roadworks` bắt vào mái nhà).

---

## 3. Ngân sách khung hình — Jetson Orin NX 16GB

Quy đổi từ số đo thật trên RTX 3060 (FP16) sang Orin NX (INT8), hệ số **≈2.06×**:

| Thành phần | Tần số | Đo trên 3060 | Ước Orin NX | Phân bổ/frame |
|---|---|---:|---:|---:|
| `yolo26s` detect @640 | 30 Hz | 6.11 ms | ~12.6 ms | **12.6 ms** |
| `yolo26s-sem` @640×384 | 15 Hz | 5.57 ms | ~11.5 ms | **5.8 ms** |
| `yolo26s-signs` @960 | 6 Hz | ~7.7 ms | ~15.8 ms | **2.6 ms** |
| Classifier màu đèn + OCR | sự kiện | — | — | **0.5 ms** |
| ByteTrack + TTC + Tầng 3 (CPU) | 30 Hz | — | — | **3.0 ms** |
| | | | **Tổng** | **≈ 24.5 ms** |

Ngân sách 30 FPS là 33.3 ms → **lọt, headroom ~26%**.

> ⚠️ Hệ số 2.06× là **ngoại suy từ spec phần cứng, chưa đo trên Orin thật**. Phải
> chạy `trtexec` trên chính thiết bị mới chốt được. Coi bảng này là ngân sách
> thiết kế, không phải kết quả đo.

> 🌡️ Headroom 26% không phải xa xỉ — cabin xe ở Việt Nam có thể 45–50°C, chạy tải
> liên tục sẽ throttle. Đừng tiêu hết headroom vào việc nâng độ phân giải.

**Về con số trong ARCHITECTURE.md:** dòng 129 ghi "60–80 FPS | 12–15 ms" trên Orin
NX. Đây là **mục tiêu chưa kiểm chứng**, không phải số đo — cần sửa hoặc ghi rõ.

---

## 4. Chốt phần cứng: tài liệu đang mâu thuẫn

| File | Ghi |
|---|---|
| `docs/PRD.md:7`, `docs/PROJECT_BRIEF.md:10` | Jetson Orin **Nano** |
| `docs/ARCHITECTURE.md:128`, `docs/DEPLOYMENT.md:26` | Jetson Orin **NX** |

Khác biệt này quyết định kết quả: **Orin NX 16GB** đạt 30 FPS thoải mái; **Orin
Nano 8GB** (chậm hơn ~2.5×) chỉ đạt ~25 FPS, phải hạ tần số `-sem` và biển báo mới
chạm 30. **Cần chốt một con và sửa các file còn lại.**

---

## 5. Cấu trúc thư mục

```
all_report/
├── README.md                        # tài liệu này
├── models/
│   ├── yolo26s-signs/               # ⭐ biển báo 27 class — ĐÃ TRAIN
│   ├── detection_yolo26s/           # ⭐ xe/người/đèn 7 class — ĐANG TRAIN
│   ├── sem_yolo26s/                 # ⭐ drivable + vạch kẻ 4 class — ĐÃ TRAIN
│   │   (mỗi thư mục: README.md + training/ + evaluation/ + inference/)
│   ├── yolo26s-detect/              # benchmark COCO gốc 640/960/1280
│   ├── yolo26s-sem/  yolo26s-depth/
│   ├── yolo12s-detect/              # đối chứng
│   ├── yolopv2/
│   └── legacy-hydranet/             # ❌ đã bỏ, giữ để tra cứu
├── datasets/traffic_signs_vn/       # xây dựng + kiểm định dữ liệu
├── temporal_stability.md            # nhấp nháy bbox + ByteTrack
└── figures/                         # ảnh minh chứng
```

Thư mục này chỉ chứa **JSON / CSV / ảnh (4.7 MB)** — commit được. **Không chứa
weights (`.pt`) hay video (`.mp4`)**; chúng nằm ở thư mục gốc của từng model:

| Model | Weights | Code + video |
|---|---|---|
| Biển báo | `training/head_traffic_signs_yolo26/weights/` | cùng thư mục |
| Detection | `training/detection_yolo26s/weights/` | cùng thư mục |
| Semantic | `training/sem_yolo26s/runs/phase2/weights/` | cùng thư mục |

---

## 6. Việc còn lại

| # | Việc | Trạng thái |
|---|---|---|
| 1 | Fine-tune `yolo26s` trên BDD100k: xe + người + 3 màu đèn | ✅ **Xong** — `detection_yolo26s` |
| 2 | Fine-tune `yolo26s-sem` cho vạch kẻ đường | ✅ **Xong** — `sem_yolo26s`, mIoU 0.6412 |
| 3 | **Đấu nối ByteTrack (Tầng 2)** | ❌ Chưa — bbox nhấp nháy 6.7%/frame, xem [`temporal_stability.md`](temporal_stability.md) |
| 4 | 🚨 **Bổ sung dữ liệu xe máy Việt Nam** | ❌ Chưa — BDD100k chỉ có 3,002 box `motor` (238:1) |
| 5 | Fine-tune biển báo trên dashcam Việt Nam | ❌ Chưa — xem mục 2.3 |
| 6 | Train lại `sem_yolo26s` ở `imgsz=960` | ❌ Chưa — vạch kẻ đang vẽ dày 1.35× |
| 7 | Hiệu chuẩn intrinsics camera (mở khoá TTC) | ❌ Chưa |
| 8 | Export TensorRT INT8 + `trtexec` trên Orin thật | ❌ Chưa — chốt ngân sách mục 3 |
| 9 | Chốt Orin Nano hay NX, sửa 4 file docs | ❌ Chưa |

> Danh sách đầy đủ kèm bối cảnh: [`../AWS_EC2_TRAINING_LOG.md`](../AWS_EC2_TRAINING_LOG.md) phần E.
