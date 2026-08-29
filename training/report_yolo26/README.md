# Báo cáo Benchmark YOLO26 trên `test_video3.mp4`

**Ngày chạy:** 27/08/2026
**Mục đích:** Đo thực tế các model YOLO26 pretrained để quyết định có thay thế kiến trúc HydraNet tự chế hay không, và để chốt ngân sách khung hình cho Jetson Orin.

## 1. Điều kiện đo

| Tham số | Giá trị |
|---|---|
| Video | `data/test/test_video3.mp4` (1920×1080, 30 fps, 5402 frames) |
| Cửa sổ đo | **frame 900–1800** (30 giây) |
| imgsz | 640 |
| Precision | FP16 |
| conf / iou | 0.25 / 0.45 |
| GPU | NVIDIA RTX 3060 12GB |
| Stack | ultralytics 8.4.129, torch 2.13.0+cu130 |

**Vì sao là frame 900–1800:** đèn giao thông trong video này xuất hiện gần như trọn vẹn ở đoạn đó. Đo từ frame 0 (như các báo cáo cũ) chỉ thấy 3 đèn trong 300 frame đầu và dẫn tới kết luận sai rằng model không nhận được đèn.

**Vì sao tách `gpu_infer_ms` khỏi `pipeline_fps`:** chỉ latency GPU thuần mới ánh xạ sang ngân sách Jetson. `pipeline_fps` bao gồm decode 1080p, vẽ overlay và encode MP4 — những chi phí chỉ tồn tại trong harness desktop này. Các báo cáo cũ trộn hai chỉ số nên không dùng để hoạch định phần cứng được.

## 2. Kết quả latency

| Model | Task | Params | mean | p50 | **p95** | max | FPS lý thuyết |
|---|---|---:|---:|---:|---:|---:|---:|
| `yolo26s` | detect | 9.50M | 6.11 ms | 6.03 | **7.07** | 12.97 | 163.6 |
| `yolo26s-sem` | semantic | 6.49M | 5.57 ms | 5.46 | **6.52** | 9.25 | 179.6 |
| `yolo26s-depth` | depth | 13.21M | 6.58 ms | 6.52 | **7.40** | 11.95 | 152.0 |
| `yolo12s` *(đối chứng)* | detect | 9.26M | 7.24 ms | 7.06 | **8.15** | 13.56 | 138.2 |

**YOLO26 nhanh hơn YOLOv12 khoảng 16%** ở cùng số tham số (6.11 vs 7.24 ms). Phù hợp với việc bỏ DFL (`reg_max: 1`) và NMS-free (`end2end: True`).

## 3. Kết quả nội dung

### Detect — yolo26s vs yolo12s (900 frame, cùng điều kiện)

| Class | yolo26s | yolo12s |
|---|---:|---:|
| car | 3977 | 3947 |
| person | 557 | 518 |
| **traffic light** | **396** | **417** |
| bus | 220 | 224 |
| **motorcycle** | **207** | **371** |
| truck | 189 | 235 |
| stop sign | 33 | 21 |

⚠️ **Chênh lệch motorcycle (207 vs 371) là điểm cần điều tra trước khi chốt model.** Xe máy là phương tiện chủ đạo ở Việt Nam. Đây là số đếm detection, **không phải độ chính xác** — chưa có ground truth nên chưa kết luận được model nào đúng: yolo12s có thể đang sinh false positive, hoặc yolo26s đang bỏ sót. Cần gán nhãn một đoạn ngắn để đối chiếu.

### Semantic — yolo26s-sem (pretrained Cityscapes, zero-shot)

Tỉ lệ pixel trung bình mỗi frame: `road` **39.12%**, `sky` 25.64%, `vegetation` 24.67%, `car` 3.10%, `building` 2.68%, `terrain` 2.02%, `sidewalk` 1.05%.

- ✅ **Drivable area dùng được ngay, không cần fine-tune** — class `road` cho tỉ lệ hợp lý với góc camera hành trình.
- ❌ **Không có class lane marking.** Cityscapes 19 class không tách vạch kẻ đường; vạch bị nuốt vào `road`. Muốn có lane geometry thì **bắt buộc fine-tune** trên BDD100k lane / CULane.

### Depth — yolo26s-depth (zero-shot, chưa calibrate)

Vùng thăm dò làn ego (75–95% chiều cao, 40–60% chiều rộng): **mean 5.44 m**, p05 4.33 m, p95 6.63 m.

✅ Giá trị mét hợp lý cho mặt đường ngay trước mũi xe, **chưa cần chạy `calibrate()`**. Pretrain có `depth-kitti` và `depth-vkitti2` (đều là dữ liệu lái xe) nên chuyển miền tốt.

## 4. Ngân sách Jetson Orin NX — hiệu chỉnh theo số đo

Quy đổi RTX 3060 FP16 → Orin NX 16GB INT8 bằng hệ số **≈ 2.06×** (×3.5 do chênh phần cứng, ÷1.7 do INT8 bù lại):

| Thành phần | Tần số | Ước Orin NX INT8 | Phân bổ/frame |
|---|---|---:|---:|
| `yolo26s` detect | 30 Hz | ~12.6 ms | **12.6 ms** |
| `yolo26s-sem` lane+drivable | 15 Hz | ~11.5 ms | **5.8 ms** |
| `yolo26s-p2` biển báo @960 | 6 Hz | ~30 ms *(chưa đo)* | **6.0 ms** |
| `yolo26n-cls` màu đèn + OCR | sự kiện | — | **0.5 ms** |
| ByteTrack + TTC + L3 (CPU) | 30 Hz | — | **3.0 ms** |
| | | **Tổng** | **≈ 28 ms** |

**Kết luận: lọt ngân sách 33.3 ms (30 FPS), nhưng headroom chỉ ~15%.**

> 📌 Đây là **hiệu chỉnh giảm** so với ước lượng ~18 ms đưa ra trước khi có số đo. Ước lượng cũ quá lạc quan. Headroom 15% là mỏng đối với môi trường cabin xe ở Việt Nam (40–50°C), nơi throttle nhiệt là rủi ro thật. Nếu cần biên an toàn, hạ `-sem` xuống 10 Hz hoặc dùng `yolo26n` thay `yolo26s` cho detect.

> ⚠️ Hệ số 2.06× vẫn là ngoại suy. Chỉ `trtexec` chạy trên chính con Orin mới chốt được.

## 5. Những gì CHƯA test được

| Model | Lý do |
|---|---|
| `yolo26s-p2` (biển báo) | `utils/downloads.py` không có suffix `-p2` — **chỉ có file yaml, không có weights pretrained**. Bắt buộc train mới có gì để đo. |
| `yolo26n-cls` (màu đèn) | Pretrained là ImageNet, chưa biết đỏ/vàng/xanh. Phải train trên crop đèn từ BDD100k. |

Đây đúng là hai model đã xác định từ trước là **bắt buộc phải fine-tune**. Không có đường tắt.

## 6. Cách chạy lại

```bash
# Lưu ý: PHẢI dùng /usr/bin/python3.14.
# venv edge_agent/.venv đang active nhưng không có ultralytics;
# bộ đầy đủ nằm ở user site-packages và venv chặn nó (ENABLE_USER_SITE=False).

cd training/report_yolo26
/usr/bin/python3.14 bench.py --model weights/yolo26s.pt       --task detect   --frames 900 --start-frame 900
/usr/bin/python3.14 bench.py --model weights/yolo26s-sem.pt   --task semantic --frames 900 --start-frame 900
/usr/bin/python3.14 bench.py --model weights/yolo26s-depth.pt --task depth    --frames 900 --start-frame 900
```

## 7. Cấu trúc thư mục

```
training/report_yolo26/
├── README.md                    # tài liệu này
├── bench.py                     # script benchmark dùng chung cho 3 task
├── weights/                     # 84 MB — yolo26s, -sem, -depth, yolo12s
└── outputs/                     # 378 MB
    ├── <model>_annotated.mp4    # video overlay 1280×720, 900 frame
    ├── <model>_results.jsonl    # kết quả từng frame
    └── <model>_report.json      # latency + thống kê nội dung
```

**Lưu ý về Git:** `weights/` (84 MB) và `outputs/*.mp4` (378 MB) không nên commit. Chỉ nên đưa vào repo `README.md`, `bench.py`, `*_report.json` và `*_results.jsonl`.
