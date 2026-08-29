# yolo26s-signs — Nhận diện Biển báo Giao thông (27 class)

**Trạng thái:** ✅ **HOÀN TẤT** — dừng chủ động ở epoch 28/100 · **Ngày:** 28/08/2026

Model chuyên biệt **chỉ nhận diện biển báo**, tách khỏi detector phương tiện/đèn.
Lý do tách: nhãn khuyết giữa hai bộ dữ liệu — xem [README tổng](../../README.md) mục 2.2.

---

## 1. Cấu hình

| Tham số | Giá trị |
|---|---|
| Kiến trúc | `yolo26s` (9.97M tham số, 27 class) |
| Khởi tạo | `yolo26s.pt` COCO, **full fine-tune** (không đóng băng) |
| Dữ liệu | `traffic_signs_vn_1280` — 8,082 train / 2,020 val |
| imgsz / batch | 1280 / 12 |
| Optimizer | **MuSGD** (Ultralytics tự chọn cho YOLO26) |
| Phần cứng | AWS EC2 `g4dn.2xlarge`, Tesla T4 15GB |
| VRAM | 14.5/15.4 GB (95%), GPU 100% |
| Nhịp | 671–717 s/epoch |

### Ba quyết định augmentation quan trọng

**`fliplr = 0.0` — không được đổi.** Ultralytics mặc định lật ngang 50% ảnh. Bộ
này có `no_left_turn` và `no_right_turn` là **hai class riêng**, cùng
`direction_mandatory` / `lane_bicycle` / `lane_motor` đều mang mũi tên có hướng.
Lật ngang sẽ **sinh nhãn sai**.

**`hsv_h = 0.010`.** Màu là ngữ nghĩa của biển báo — viền đỏ là cấm, nền xanh là
hiệu lệnh. Dịch hue nhiều là phá nhãn.

**`erasing = 0.0`, `mixup = 0.0`.** Che mất pictogram thì nhãn còn lại vô nghĩa.

---

## 2. Đường hội tụ

| Epoch | box | cls | mAP50 | mAP50-95 |
|---:|---:|---:|---:|---:|
| 1 | 1.155 | 6.527 | **0.5524** | 0.3847 |
| 5 | 1.173 | 0.767 | **0.8124** | 0.5565 |
| 10 | 1.116 | 0.598 | **0.8750** | 0.6033 |
| 15 | 1.069 | 0.545 | **0.9176** | 0.6710 |
| 20 | 1.023 | 0.484 | **0.9243** | 0.6655 |
| **21** | 1.019 | 0.460 | 0.9429 | **0.7094** ← đỉnh |
| 26 | 1.006 | 0.436 | **0.9487** | 0.6961 |
| 28 | — | — | — | — (dừng) |

### Vì sao dừng ở epoch 28

`mAP50-95` đạt đỉnh **0.7094 ở epoch 21** rồi đi xuống liên tục 7 epoch
(0.7029 → 0.6996 → 0.6961 → 0.6809). `mAP50` vẫn nhích lên tới 0.9487 nhưng đó là
model tìm ra vật thể tốt hơn trong khi **khoanh box kém chính xác dần** — dấu hiệu
bắt đầu overfit.

`patience=25` sẽ để nó chạy tới epoch 46 mới tự dừng, và tới epoch 100 mất thêm
~15 giờ. Phần lợi còn lại **không giải quyết được vấn đề thật** là khoảng cách
domain (xem mục 5) — train thêm trên street-view Trung Quốc không làm model nhận
biển Việt Nam tốt hơn.

> 📌 **Chưa chạy pha `close_mosaic`.** Cấu hình đặt `close_mosaic=15`, tức mosaic
> sẽ tắt ở 15 epoch cuối (86–100) — giai đoạn thường cho một cú nhảy thật. Dừng
> sớm nên bỏ mất phần này. Có thể lấy lại rẻ bằng cách fine-tune ~10 epoch từ
> `best.pt` với `mosaic=0`, `lr0≈0.001` (~2 giờ thay vì 15).

**So sánh với model cũ:** run `head3` (yolov12s, 38 class, TT100K chưa lọc) đạt
mAP50 0.815 ở **epoch 16**. Bản này vượt mốc đó ở **epoch 5**.

`cls` giảm 6.527 → 0.436 (giảm 15 lần). Con số cao ở epoch 1 là warmup của head 27
class khởi tạo mới, cộng với việc YOLO26 cộng loss cả hai nhánh one2many + one2one
của head `end2end` — không phải lỗi.

---

## 3. Đánh giá trên tập val (2,020 ảnh)

**Tổng thể: mAP50 `0.9436` · mAP50-95 `0.7117` · P `0.882` · R `0.880`**

**24/27 class đạt mAP50 ≥ 0.90. Không class nào dưới 0.82.**

Bảng đầy đủ: [`evaluation/eval_val.json`](evaluation/eval_val.json)

### Class hiếm KHÔNG hỏng — dự đoán ban đầu đã sai

| Class | Box train | mAP50 |
|---|---:|---:|
| `no_vehicles` | **58** (ít nhất) | **0.992** |
| `w_other_danger` | 75 | 0.915 |
| `w_roadworks` | 101 | 0.825 |

`no_vehicles` chỉ 58 ảnh train mà đạt 0.992 — gần cao nhất bảng. Nó là **vòng tròn
đỏ rỗng, hình dáng độc nhất**. Kết luận: **mất cân bằng 91:1 không giết class hiếm
khi class đó đủ khác biệt về thị giác.**

### Chỗ yếu thật: nhóm tam giác vàng

Bốn class kém nhất đều là tam giác vàng — `w_roadworks` 0.825, `w_crossroad` 0.842,
`w_pedestrian` 0.900, `w_children` 0.956. Chúng giống hệt nhau ở khung ngoài, chỉ
khác pictogram bé bên trong — đúng thứ bị xoá mất ở độ phân giải thấp.

→ Đây là nhóm mà **head P2/4** (`train.py --p2`) sẽ giúp, không phải nhóm class hiếm.

`pedestrian_crossing` có mAP50 0.958 nhưng mAP50-95 chỉ 0.531 — **phát hiện tốt
nhưng khoanh box lệch**.

---

## 4. Chạy thử trên video Việt Nam

| | [test_video3](inference/test_video3.json) | [test_video_01_hd](inference/test_video_01_hd.json) |
|---|---:|---:|
| Độ phân giải | 1920×1080 | 1280×720 |
| Frame xử lý | 1,650 (55s) | 3,631 (121s) |
| Latency mean / p95 | 11.62 / 12.88 ms | 10.34 / 11.62 ms |
| FPS lý thuyết | 86.1 | 96.7 |
| Frame có detection | 480 | 705 |
| Tổng detection | 774 | 816 |

### Class chuyển miền tốt

| Class | video3 | video01 | p50 conf | Đánh giá |
|---|---:|---:|---:|---|
| `no_entry` (P.102) | 291 | 315 | 0.67–0.81 | ✅ Rất chắc |
| `pedestrian_crossing` (I.423) | — | 280 | **0.82** (đỉnh 0.97) | ✅ Chắc nhất |
| `direction_mandatory` (R.301) | 158 | — | 0.76 | ✅ Chắc |

### Class sinh false positive

| Class | Bắt nhầm vào | p50 conf | Số ≥0.75 |
|---|---|---:|---:|
| `height_limit` | **lan can đường** (video3) | 0.40 | **0** |
| `w_roadworks` | **mái nhà hình tam giác** (video01) | 0.35 | **0** |
| `no_overtaking` | vật thể tròn mờ | 0.39–0.42 | 0–4 |
| `speed_limit` | vòng tròn mờ (video01) | 0.36 | **0** |

Quy luật: model bắt nhầm vào **hình dạng hình học cơ bản trong khung cảnh Việt Nam**
— tam giác mái nhà, vòng tròn lan can. Đây là biểu hiện của khoảng cách domain.

### ⚠️ Ngưỡng confidence: đặt 0.6 khi triển khai

| | video3 | video01 |
|---|---:|---:|
| conf ≥ 0.6 | 56% | 55% |
| conf ≥ 0.75 | 41% | 36% |

Hai video độc lập cho con số gần trùng khít. Detection đúng ở conf **0.67–0.97**,
false positive ở **0.26–0.50** — hai phân bố gần như không chồng lấn.

Ở `conf = 0.6`: `w_roadworks` về 0, `speed_limit` còn 1, trong khi
`pedestrian_crossing` giữ 208/280 và `no_entry` giữ 181/315.

**Trong ADAS, cảnh báo "giới hạn chiều cao" giả do nhìn nhầm lan can là cảnh báo
sai gửi thẳng tới tài xế.** Đây không phải chỉnh cho đẹp số.

---

## 5. Hạn chế

**Domain chưa đúng.** TT100K là ảnh **street-view panorama Trung Quốc** (FOV siêu
rộng, méo thùng, hướng nhìn tuỳ ý, thấy cả bóng giàn camera), không phải camera
hành trình. Bộ lọc đã sửa **taxonomy** (loại biển chữ Hán) nhưng **phân bố ảnh**
thì chưa.

→ Model này là **pretrain tốt, chưa phải bản xuất xưởng**. Bắt buộc fine-tune tiếp
trên dashcam Việt Nam. Xem [`datasets/traffic_signs_vn/`](../../datasets/traffic_signs_vn/).

Tin tốt: khoảng cách domain **hẹp hơn lo ngại** — không hỏng toàn diện, mà hỏng có
chọn lọc ở đúng nhóm đã dự đoán (biển nhỏ, mờ). Nhóm biển lớn tương phản cao dùng
được ngay.

---

## 6. File

```
yolo26s-signs/
├── training/results.csv        # đường hội tụ đầy đủ
├── training/args.yaml          # cấu hình gốc Ultralytics
├── training/smoke_results.csv  # smoke test 3 epoch ở local
├── evaluation/eval_val.json    # bảng 27 class
└── inference/*.json            # 2 video
```

### Weights

| File | Epoch | fitness | Dùng khi nào |
|---|---:|---:|---|
| `BEST_signs_vn27_ep21.pt` | **21** | 0.70942 | ⭐ **Bản chính thức** |
| `last_signs_vn27_ep28.pt` | 28 | — | mAP50 cao hơn (0.946) nhưng box kém hơn |

Đặt tại `training/head_traffic_signs_yolo26/weights/`.

> ⚠️ Ultralytics chọn `best.pt` theo **mAP50-95**, không theo mAP50. Nên bản tốt
> nhất là epoch 21 chứ không phải epoch 26 (nơi mAP50 đạt đỉnh 0.9487).

### Nơi khác

- Video kết quả: `training/head_traffic_signs_yolo26/outputs/`
- Code: `training/head_traffic_signs_yolo26/{train,evaluate,predict}.py`
- Dữ liệu: `data/RoadWatch_Dataset/traffic_signs_vn_1280/`
