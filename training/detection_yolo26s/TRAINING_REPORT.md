# Báo cáo Huấn luyện — `detection_yolo26s` (BDD100k 7 class)

**Ngày:** 28/08/2026 · **Máy:** AWS EC2 `g4dn.2xlarge`, Tesla T4 15GB · **Trạng thái:** ✅ đã kết thúc

Báo cáo cho lượt train pha 2 đã chạy xong trên EC2 và được kéo về đầy đủ.
Số trong đây đo lại tại local trên chính `best.pt` tải về, không chép từ log.

> ℹ️ **Tài liệu này mô tả v1.** Lượt **v2** (9 thay đổi, 20.000 ảnh, `imgsz=1280`)
> đã chạy xong 28/08 và **thay thế v1 làm bản dùng chính**:
>
> | | v1 (ep18, @960) | **v2 (ep12, @1280)** |
> |---|---:|---:|
> | mAP50 / mAP50-95 | 0.6402 / 0.3361 | **0.6633 / 0.3539** |
> | Precision / Recall | 0.665 / 0.596 | **0.680 / 0.622** |
>
> Weights: `weights/BEST_detection_bdd20k_v2_ep12.pt` ·
> per-class: `runs_ec2/phase2_v2/eval_val_v2_1280.json` ·
> phân tích đầy đủ: [`../AWS_EC2_TRAINING_LOG.md` §C.2](../AWS_EC2_TRAINING_LOG.md).
>
> Cả 7 class đều tăng. Nhưng **giả thuyết "vật nhỏ" của mục 2 dưới đây KHÔNG được
> xác nhận**: `car`/`large_vehicle` (class lớn nhất) tăng nhiều nhất +3,3 mAP50-95,
> còn `tl_yellow` chỉ +0,15. Công lớn thuộc về việc mở dữ liệu 7k → 16k ảnh, không
> phải `imgsz`.

---

## 1. Kết quả

| | mAP50 | mAP50-95 | Precision | Recall |
|---|---:|---:|---:|---:|
| **`best.pt` (epoch 18)** | **0.6393** | **0.3358** | 0.6636 | 0.5956 |
| `last.pt` (epoch 38) | 0.6373 | 0.3320 | 0.6710 | 0.5977 |

Train dừng ở **epoch 38/60** do early-stop (`patience = 20` tính từ đỉnh ở epoch 18).
Tổng 3.60 giờ, 341 s/epoch.

Per-class (val 2.000 ảnh / 39.914 box, imgsz 960):

| Class | mAP50 | mAP50-95 | GT box |
|---|---:|---:|---:|
| car | 0.786 | 0.494 | 19.976 |
| person | 0.731 | 0.377 | 10.275 |
| tl_green | 0.709 | 0.294 | 3.080 |
| large_vehicle | 0.706 | **0.501** | 2.624 |
| two_wheeler | 0.587 | 0.296 | 1.327 |
| tl_red | 0.579 | 0.224 | 2.156 |
| **tl_yellow** | **0.383** | 0.166 | 476 |

### File đã lưu

| File | Nội dung |
|---|---|
| `weights/BEST_detection_bdd7_ep18_stripped.pt` | **best.pt đã strip optimizer (20 MB) — bản dùng để deploy** |
| `weights/BEST_detection_bdd7_ep18.pt` | bản tải giữa chừng, còn optimizer (60 MB), trọng số **trùng bit-for-bit** |
| `weights/last_detection_bdd7_ep38.pt` | epoch cuối, kém hơn best |
| `runs_ec2/phase2/` | results.csv, args.yaml, confusion matrix, PR/F1 curves, val_batch |
| `runs_ec2/phase1/` | tương tự cho pha 1 |

> ⚠️ `strip_optimizer` đặt `epoch = -1` và `best_fitness = None` trong checkpoint. Không
> đọc được epoch từ file đã strip — phải đối chiếu `train_metrics` với `results.csv`.
> Đây đúng là bẫy ở bài học D.7.

---

## 2. Ba phát hiện từ lượt train này

### 2.1. 🚨 Lỗi chủ đạo là BỎ SÓT, không phải nhầm class

Ma trận nhầm lẫn (val 2.000 ảnh) — cột = nhãn thật:

| Class | GT | **bỏ sót %** | nhầm sang class khác % |
|---|---:|---:|---:|
| person | 10.275 | **35.7** | 0.3 |
| two_wheeler | 1.327 | **44.6** | 3.2 |
| car | 19.976 | **29.9** | 1.8 |
| large_vehicle | 2.624 | 25.1 | 10.5 |
| tl_red | 2.156 | **46.0** | 4.1 |
| tl_yellow | 476 | 42.9 | **21.4** |
| tl_green | 3.080 | 29.3 | 0.5 |

Kể cả `car` — class đông nhất, 65.205 box train — vẫn **bỏ sót 30%**. Model
không nhầm lẫn giữa các class; nó **không nhìn thấy vật thể**. Recall tổng 0.596.

**Hệ quả cho Tầng 2:** ByteTrack không thể bù cho vật thể chưa bao giờ được phát
hiện. Recall là trần cứng của toàn bộ pipeline phía sau.

Riêng `tl_yellow` có thêm lỗi thứ hai: **19.7% đèn vàng thật bị đoán thành `tl_red`**.

### 2.2. 🚨 Đây là bài toán VẬT NHỎ, và `imgsz = 960` đang làm nó tệ đi

Đo phân bố kích thước trên 154.107 box train (ảnh gốc 1280×720):

| Class | cạnh TB (px) | < 16px | < 32px |
|---|---:|---:|---:|
| large_vehicle | 109.7 | 2.0% | 18.2% |
| car | 68.4 | 10.7% | 41.3% |
| two_wheeler | 63.1 | 3.8% | 25.4% |
| person | 42.7 | 6.8% | 47.1% |
| **tl_yellow** | **22.9** | 31.1% | **84.0%** |
| **tl_red** | **22.2** | 34.0% | **84.8%** |
| **tl_green** | **20.9** | 39.0% | **87.6%** |

**Ảnh gốc BDD100k là 1280×720. Train ở `imgsz = 960` là thu nhỏ 0.75×.**

Đèn giao thông cạnh trung bình 21 px → còn **15.7 px**. Tầng phát hiện nhỏ nhất
của YOLO là P3 (stride 8), nên vật 15.7 px chỉ chiếm **~2×2 ô** trên feature map.
Đó là giới hạn vật lý của P3, không phải chuyện train thêm là xong.

Tính chung: **25.7% toàn bộ vật thể tụt xuống dưới 16 px** sau khi hạ về 960.

Đây giải thích trực tiếp bảng ở 2.1: ba class đèn có tỉ lệ vật nhỏ cao nhất cũng
là ba class bỏ sót nhiều nhất.

### 2.3. Pha `close_mosaic` CHƯA TỪNG CHẠY — lặp lại đúng sai lầm của model biển báo

`epochs = 60`, `close_mosaic = 15` → mosaic chỉ tắt từ **epoch 45**.
Early-stop dừng ở **epoch 38**. Pha tinh chỉnh không mosaic không bao giờ chạy.

Đây chính xác là điều đã ghi cho `sign_traffic_yolo26s` (dừng ep 28/100, pha
mosaic-off ở ep 86–100 chưa chạy) — và đã lặp lại nguyên vẹn.

> **Nguyên tắc rút ra:** `close_mosaic` tính ngược từ `epochs` cấu hình, còn
> early-stop cắt theo `patience`. Hai cơ chế này không biết đến nhau. Nếu
> `patience` nhỏ hơn `close_mosaic` thì pha mosaic-off là **không thể chạy** —
> phải chọn `epochs`/`patience`/`close_mosaic` sao cho tương thích.

---

## 3. 20 epoch cuối không đóng góp gì

| epoch | mAP50 | mAP50-95 |
|---:|---:|---:|
| 18 | 0.6393 | **0.3358** ← best |
| 23 | 0.6403 | 0.3352 |
| 29 | 0.6401 | 0.3354 |
| 38 | 0.6373 | 0.3320 |

Chênh lệch top-5 chỉ **0.1%**. Model hội tụ ở epoch 18 và đi ngang 20 epoch
(~1.9 giờ T4) trước khi early-stop kích hoạt.

`lr0 = 0.001`, `lrf = 0.01`, `cos_lr = false` → suy giảm tuyến tính trên trục 60
epoch, nên ở epoch 38 lr vẫn còn 0.00039. Lịch LR đang được kéo dài cho một
chân trời mà train không bao giờ đi tới.

---

## 4. Cấu hình đã dùng

```yaml
model: runs/phase1/weights/best.pt   # pha 1: freeze=10, lr0=0.01, 5 epoch
data: detection_bdd7 (7.000 train / 2.000 val, 154.107 box)
imgsz: 960          batch: 16         epochs: 60 (dung o 38)
optimizer: MuSGD    lr0: 0.001        lrf: 0.01      cos_lr: false
patience: 20        close_mosaic: 15  freeze: null
mosaic: 1.0         scale: 0.5        fliplr: 0.5
hsv_h: 0.01         hsv_s: 0.5        hsv_v: 0.4     erasing: 0.0
```

Hai pha hoạt động đúng như thiết kế: mAP không sụp khi mở backbone
(pha 1 → pha 2: 0.5912 → 0.6196). `optimizer = MuSGD` đặt tường minh, không dính
bẫy `auto` ghi đè `lr0`.

---

## 5. Hạ tầng

| | |
|---|---|
| Instance | `i-07740dd1e7fa4675e` (`train_model`), `g4dn.2xlarge`, `13.229.249.54` |
| Dataset trên EC2 | `/opt/dlami/nvme/data/detection_bdd7` (645 MB) — **ephemeral, mất khi Stop** |
| Run gốc | `/home/ubuntu/roadwatch/detection_yolo26s/runs/phase2` |
| **Ảnh BDD100k gốc** | ✅ **đủ 70.000 train + 10.000 val tại local** `data/raw/bdd100k_images_100k/images/` |

> ⚠️ `python3.14` local: dataloader `workers > 0` chết với `ConnectionResetError`
> (forkserver). Chạy `val`/`predict` local phải đặt `workers = 0`.

---

## 6. Lượt 2 (v2) — những gì thay đổi và vì sao

Mỗi thay đổi dưới đây đều truy ngược được về một số đo ở mục 2, không có thay đổi
nào vì "thường người ta làm thế".

| # | Thay đổi | Từ → Đến | Bằng chứng |
|---|---|---|---|
| 1 | **`imgsz`** | 960 → **1280** | §2.2 — 1280 là độ phân giải GỐC của BDD100k. 960 bóp đèn giao thông từ 21px còn 15.7px, dưới ngưỡng P3 biểu diễn được |
| 2 | **Số ảnh train** | 7.000 → **16.000 duy nhất** | §2.1 — recall là nút thắt ở MỌI class, kể cả `car` bỏ sót 30% |
| 3 | **Nhân bản `tl_yellow` ×4** | — | Mở rộng 7k→20k làm `car:tl_yellow` xấu đi 22:1 → **66:1**; nhân bản kéo về **18:1** |
| 4 | **`hsv_h`** | 0.010 → **0.0** | §2.1 — 19.7% đèn vàng thật bị đoán thành `tl_red`. Màu là đặc trưng phân biệt DUY NHẤT của ba class `tl_*` |
| 5 | **`hsv_s`** | 0.50 → 0.40 | cùng lý do #4 |
| 6 | **`scale`** | 0.50 → **0.40** | §2.2 — 85% đèn đã nhỏ hơn 32px; thu nhỏ thêm là chế tạo vật thể không thể phát hiện rồi phạt model vì nó |
| 7 | **`epochs` / `patience` / `close_mosaic`** | 60/20/15 → **30/12/8** | §2.3 + §3 — model hội tụ ở ep 18 rồi đi ngang 20 epoch; và cấu hình cũ khiến pha `close_mosaic` **bất khả thi** |
| 8 | **`cos_lr`** | false → **true** | §3 — lịch tuyến tính trên trục 60 epoch bị cắt ở 38, lr còn 0.00039 khi dừng |
| 9 | **Bỏ pha 1** | — | Head 7 class KHÔNG còn khởi tạo ngẫu nhiên. Pha 1 sinh ra để chặn gradient của head mới phá feature COCO; lý do đó đã hết. Khởi tạo thẳng từ `best.pt` (mAP50 0.639) thay vì từ COCO |

### Quan hệ giữa `epochs`, `patience`, `close_mosaic`

Cấu hình mới: `epochs=30`, `close_mosaic=8` → tắt mosaic từ **epoch 22**;
`patience=12`. Nếu đỉnh rơi vào khoảng epoch 15–20 thì early-stop sớm nhất là
epoch 27 → **pha tắt mosaic chắc chắn chạy**. Đây là điều kiện lượt 1 vi phạm.

### Val set giữ nguyên — so sánh mới công bằng

Bộ lấy mẫu là **tất định** (sắp theo điểm chất lượng, lấy top-N) và train/val lấy
từ hai split BDD riêng biệt. Tăng `--train-size` mà giữ `--val-size 2000` cho ra
**đúng 2.000 ảnh val cũ** (đã kiểm: trùng 2000/2000, 0 ảnh chỉ có ở bộ cũ) và
train là **tập cha thực sự** của bộ 7.000. Rò rỉ train/val: **0**.

### 🚨 Điều KHÔNG chữa được bằng lượt train này

**Đèn vàng đã cạn nguồn dữ liệu.** Cả BDD100k chỉ có 3.423 box `tl_yellow`, và bộ
20.000 ảnh đã chứa **3.138 box — tức 92% toàn bộ đèn vàng tồn tại trong BDD100k**.
Nhân bản ×4 chỉ cân lại tỉ trọng gradient, **không tạo thêm thông tin mới**.

Muốn `tl_yellow` thật sự tốt thì phải có dữ liệu đèn vàng mới — và đây là chỗ nó
gặp đúng khoảng trống lớn nhất của dự án: **dữ liệu đường phố Việt Nam**.

### Cần đo sau khi train xong

Model train ở 1280 nhưng ngân sách khung hình 30 FPS **không cho phép deploy ở
1280** (~24.9 ms/frame trên Orin, chiếm 75% ngân sách 33.3 ms). Bắt buộc đo mAP ở
**cả 1280 lẫn 960** rồi mới chốt độ phân giải triển khai — chênh lệch giữa hai
con số đó chính là cái giá phải trả cho việc chạy đủ 30 FPS.
