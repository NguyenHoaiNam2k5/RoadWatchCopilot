# Kế hoạch Tổng thể Tầng 1 — Bốn Mô hình Perception

**Cập nhật:** 28/08/2026 · **Phần cứng đích:** NVIDIA Jetson Orin NX 16GB · **Mục tiêu:** 30 FPS

Tài liệu này là kế hoạch thi công cho Tầng 1 (Unified Perception). Số đo trong đây
lấy từ [`all_report/`](all_report/) — đã đo thật, không phải ước lượng, trừ chỗ ghi rõ.

---

## 0. Tổng quan

```
Camera 30 FPS
     │
     ├──[30 Hz]──> detection_yolo26s ──> xe, người, đèn đỏ/vàng/xanh
     │
     ├──[6 Hz]───> sign_traffic_yolo26s ──> 27 loại biển báo
     │
     ├──[15 Hz]──> yolo26s-sem ──────────> vùng chạy được + vạch kẻ đường
     │
     └──[10 Hz]──> yolo26s-depth ────────> chiều sâu (đối chứng, không phải nguồn chính)
                                                │
                              Tầng 2: ByteTrack + TTC + Cut-in (CPU)
```

| # | Model | Nhiệm vụ | Trạng thái | Tần số |
|---|---|---|---|---|
| 1 | `yolo26s-depth` | Chiều sâu | ✅ **Xong — không cần train** | 10 Hz |
| 2 | `sign_traffic_yolo26s` | Biển báo (27 class) | ✅ **Đã train** (mAP50 **0.9583**, sau pha tắt mosaic) | 6 Hz |
| 3 | `detection_yolo26s` | Xe, người, **đèn giao thông** | ✅ **v2 đã train** (mAP50 **0.6633**, ep 12) | **30 Hz** |
| 4 | `yolo26s-sem` | Vùng chạy được + vạch kẻ | ✅ **Đã train** (mIoU 0.6412) | 15 Hz |

---

## ⚖️ Nguyên tắc ưu tiên — ĐỘ CHÍNH XÁC TRƯỚC, ĐỘ TRỄ SAU

**Quyết định (28/08/2026): ưu tiên độ chính xác. Không tối ưu độ trễ quá mức.**

Mọi kết luận trong tài liệu này viết trước ngày đó đều lấy ngân sách **33.3 ms /
30 FPS làm ràng buộc cứng**, và nhiều lựa chọn đã bị loại *chỉ vì* ngân sách chứ
không phải vì kém chính xác. Từ nay đọc ngược lại: **ngân sách khung hình là mục
tiêu cần cân nhắc, không phải hàng rào chặn.**

### Vì sao đây là quyết định hợp lý, không phải nới lỏng tuỳ tiện

**① Chính "ràng buộc cứng" đó chưa từng được đo.** Hệ số quy đổi **2.06×** từ RTX
3060 sang Orin NX là **ngoại suy từ spec phần cứng** (xem cảnh báo cuối §5).
Chưa ai chạy `trtexec` trên Orin thật. Siết thiết kế theo một con số chưa kiểm
chứng, rồi hy sinh độ chính xác cho nó, là siết nhầm chỗ.

**② Độ trễ nhận thức nhỏ hơn nhiều so với thời gian phản ứng của tài xế.** Ở
60 km/h (16.7 m/s), quãng đường xe đi được trong thời gian xử lý một khung:

| tần số | ngân sách | xe đi được | so với phản ứng người (~1.2 s ≈ 20 m) |
|---:|---:|---:|---:|
| 30 FPS | 33.3 ms | 0.56 m | 2.8% |
| 20 FPS | 50.0 ms | 0.83 m | 4.2% |
| 15 FPS | 66.6 ms | 1.11 m | 5.6% |
| 10 FPS | 100 ms | 1.67 m | 8.4% |

Hạ từ 30 xuống 15 FPS thêm **1.11 m** vào quãng đường cảnh báo. Còn bỏ sót một
chiếc xe máy thì mất **toàn bộ** cảnh báo. Hai loại sai số này không cùng bậc.

**③ Bỏ sót là lỗi không cứu được; chậm là lỗi cứu được.** Ma trận nhầm lẫn của
`detection_yolo26s` cho thấy lỗi chủ đạo là **bỏ sót 25–46% vật thể**, không phải
nhầm class. ByteTrack ở Tầng 2 vá được nhấp nháy, nhưng **không thể bám một vật
chưa bao giờ được phát hiện** — recall là trần cứng của toàn bộ pipeline phía sau.

### 🚫 Ranh giới: chỗ độ trễ ngừng là đánh đổi và thành lỗi đúng-sai

Nới độ trễ **không phải là vô hạn**. Ba thứ vẫn phải giữ:

1. **Nhịp khung hình phải ĐỀU.** TTC = Z/Δv tính vận tốc từ hiệu vị trí chia
   khoảng thời gian. Nếu pipeline không kịp và **rớt khung không đều**, Δt biến
   động và nhiễu đi thẳng vào ước lượng vận tốc. Chạy 15 FPS ổn định **tốt hơn**
   chạy 30 FPS mà rớt khung thất thường.
2. **Đường phản xạ của Tầng 3 không được chậm.** FCW phải kêu ở ~0 ms — nhưng nó
   chạy trên CPU theo cơ chế rule-based, **không phụ thuộc tốc độ Tầng 1**, miễn
   Tầng 1 vẫn cấp dữ liệu đủ dày cho TTC.
3. **Nhiệt.** Cabin xe Việt Nam 45–50 °C; chạy sát 100% GPU liên tục sẽ throttle,
   và throttle gây đúng hiện tượng rớt khung không đều ở điểm 1. Headroom vẫn là
   **bảo hiểm nhiệt**, không phải chỗ để tiêu bằng hết.

**Sàn thực dụng: ~15 FPS ổn định.** Dưới mức đó thì bám vết và TTC bắt đầu hỏng
thật, không còn là chuyện "chậm hơn một chút".

### Những kết luận trong tài liệu này cần đọc lại

| Mục | Kết luận cũ (do độ trễ) | Đọc lại theo ưu tiên mới |
|---|---|---|
| §1 | *"Bỏ `yolo26s-depth` khỏi đường chạy real-time"* | **Giữ lại.** Nó là kiểm chứng chéo, và depth hình học thay thế nó thì **chưa hiệu chuẩn intrinsics** — đo thật chỉ 45% vật thể có chiều sâu, trung vị 33.1 m (quá xa cho cảnh đường phố) |
| §3 | *"`imgsz = 960` — thoả hiệp để chạy 30 Hz"* | **Dùng 1280 (độ phân giải gốc BDD).** 960 bóp đèn giao thông từ 21 px còn 15.7 px. Lượt train v2 đã chuyển sang 1280; nên **triển khai cũng ở 1280**, đừng hạ lúc suy luận |
| §4 | *"YOLOPv2 nặng hơn nhiều (38.9M vs 6.49M) nên sẽ thay"* | **Đánh giá lại bằng độ chính xác.** Xem `layer1_pipeline_v2/README.md`: mặt nạ vạch kẻ của YOLOPv2 **sạch hơn hẳn**; nó thua ở A/B chủ yếu vì bị ép hạ xuống 10 Hz cho vừa ngân sách. Ở 30 Hz thì chưa ai đo |
| §5 | *"Headroom chỉ ~8%"*, *"đừng tiêu headroom vào nâng độ phân giải"* | Vẫn giữ cảnh báo **nhiệt**, nhưng bỏ vai trò *hàng rào chặn*. Nâng độ phân giải để bớt bỏ sót là **đánh đổi được phép** |
| §6 | Thứ tự thi công xếp theo "đường găng 30 FPS" | Việc **đo TensorRT INT8 trên Orin thật** (ưu tiên 5) **lên trước**: chừng nào chưa có số thật thì mọi tranh luận ngân sách đều là ngoại suy |

### Cách áp dụng khi có lựa chọn

> Khi phải chọn giữa hai phương án, **chọn cái chính xác hơn**, rồi ghi lại chi
> phí độ trễ kèm số đo. Chỉ loại một phương án vì độ trễ khi nó phá **sàn 15 FPS
> ổn định** hoặc gây throttle nhiệt — và phải nói rõ đang loại vì lý do đó.
>
> Ngược lại, tuyệt đối **không** đánh đổi độ chính xác lấy độ trễ ở những chỗ đã
> có bằng chứng gây lỗi nguy hiểm: `conf = 0.6` cho biển báo, `hsv_h = 0` cho
> nhóm `tl_*`, và **không** hạ độ phân giải của nhánh phát hiện đèn giao thông.

---

## 1. `yolo26s-depth` — Chiều sâu · ✅ KHÔNG CẦN TRAIN

### Trạng thái

Dùng được ngay ở dạng zero-shot. Đã đo trên `test_video3.mp4`, 900 frame:

| Chỉ số | Giá trị |
|---|---:|
| Latency @640 FP16 (RTX 3060) | **6.58 ms** (p95 7.40) |
| Tham số | 13.21M |
| Chiều sâu làn ego | **5.44 m** (p05 4.33 / p95 6.63) |

Giá trị mét hợp lý cho mặt đường trước mũi xe. Pretrain gồm `depth-kitti` và
`depth-vkitti2` — đều là dữ liệu lái xe nên chuyển miền tốt.

### ⚠️ Nhưng KHÔNG dùng làm nguồn chính cho TTC

`model.calibrate(data=...)` chỉ khớp hàm log-affine **toàn cục**
`d' = exp(a·log d + b)` — đó là hiệu chỉnh tỉ lệ chung, **không phải độ chính xác
mét theo từng pixel**.

**Nguồn chính cho TTC là ước lượng hình học:**

```
Z ≈ (f_y · H_camera) / (y_đáy_bbox − y_đường_chân_trời)
```

Giả định mặt đường phẳng + intrinsics camera. Chi phí **~0 ms**, và đây là cách
ADAS thương mại (kiểu Mobileye) làm. `yolo26s-depth` giữ vai trò **kiểm chứng
chéo** và cấp ngữ cảnh cho Tầng 4.

### Việc còn lại

| Việc | Ghi chú |
|---|---|
| Hiệu chuẩn intrinsics camera thật | Bắt buộc cho công thức hình học |
| Chạy `calibrate()` trên ~vài trăm ảnh có GT | Tuỳ chọn, chỉ vài phút |
| Quyết định tần số | 10 Hz là đủ; hoặc chạy theo yêu cầu Tầng 4 |

> 🚫 **Depth Anything V2 phải ra khỏi đường chạy real-time.** DAv2 là ViT xuất
> dense depth toàn ảnh, ~50–100 ms/frame trên Orin NX — một mình nó đã vượt ngân
> sách 33.3 ms. Giữ DAv2 làm ground truth hiệu chỉnh offline.

---

## 2. `sign_traffic_yolo26s` — Biển báo · ✅ ĐÃ TRAIN

### Kết quả

| Chỉ số | Lượt 1 (ep21) | **Sau pha tắt mosaic (ep8)** |
|---|---:|---:|
| **mAP50 / mAP50-95** (val TT100K) | 0.9436 / 0.7117 | **0.9583 / 0.7394** |
| Precision / Recall | 0.882 / 0.880 | **0.888 / 0.922** |
| Class ≥ mAP50 0.90 | 24/27 | **25/27** |
| Class thấp nhất | `w_roadworks` 0.825 | `w_roadworks` 0.841 |
| Latency @1280 / @960 (3060) | 11.62 ms / ~7.7 ms | không đổi (cùng kiến trúc) |

Weights: `head_traffic_signs_yolo26/weights/BEST_signs_vn27_nomosaic_ep8.pt`
Chi tiết: [`all_report/models/yolo26s-signs/`](all_report/models/yolo26s-signs/) ·
số liệu đầy đủ ở [`AWS_EC2_TRAINING_LOG.md` §C.1](AWS_EC2_TRAINING_LOG.md)

### Bốn việc còn lại, xếp theo giá trị

**① Đặt `conf = 0.6` khi triển khai — làm ngay, tốn 1 phút**

Hai video độc lập cho kết quả gần trùng khít:

| | test_video3 | test_video_01_hd |
|---|---:|---:|
| Detection đúng | conf 0.67–0.97 | conf 0.67–0.97 |
| False positive | conf 0.26–0.50 | conf 0.26–0.50 |
| Còn lại @0.6 | 56% | 55% |

Ở `conf 0.6`, các lỗi nguy hiểm biến mất hoàn toàn: `height_limit` bắt vào **lan
can đường**, `w_roadworks` bắt vào **mái nhà hình tam giác**. Trong ADAS, cảnh báo
"giới hạn chiều cao" giả là cảnh báo sai gửi thẳng tới tài xế.

**② Fine-tune trên dashcam Việt Nam — quan trọng nhất, tốn nhiều công nhất**

TT100K là ảnh **street-view panorama Trung Quốc** (FOV siêu rộng, méo thùng, hướng
nhìn tuỳ ý, thấy cả bóng giàn camera). Bộ lọc đã sửa **taxonomy**; **phân bố ảnh**
thì không thể sửa bằng cách lọc.

| Nguồn dữ liệu | Quy mô | Ghi chú |
|---|---|---|
| **Zalo AI Challenge 2020** | 5,086 ảnh / 10,892 box, 7 nhóm | Vẫn là Street View; vật thể <10×10 px |
| **VTSDB100** | 100 class, quay tại TP.HCM | Cần liên hệ tác giả |
| **Tự gán nhãn** `data/test/` | 500–1,000 frame | Đúng domain nhất, không thể tránh |

**③ ~~Thử `--p2` cho nhóm tam giác vàng~~ — ⬇️ HẠ ƯU TIÊN sau khi đo**

Chẩn đoán cũ: bốn class kém nhất đều là tam giác vàng, giống nhau ở khung ngoài,
khác ở **pictogram bé bên trong** → head P2/4 sẽ giúp.

**Phép đo bác bỏ phần lớn chẩn đoán đó.** Chỉ tắt mosaic 12 epoch, đúng bốn class
ấy tăng **nhiều nhất bảng**: `w_roadworks` +5,9 · `w_crossroad` +5,8 ·
`w_pedestrian` +4,6 · `w_children` +2,0 (mAP50-95). Phần lớn khoảng cách là **hộp
lỏng**, không phải nhầm pictogram. P2/4 có thể còn giúp thêm, nhưng giá của nó là
**train lại từ đầu ~10h** — chưa đáng, cần chẩn đoán lại trước.

**Thứ CÒN LẠI mới đáng chẩn đoán:** hộp lỏng đã dời sang nhóm class khác —
`pedestrian_crossing` mAP50 0.972 / mAP50-95 **0.564** (chênh **41 điểm**),
`no_entry` 30 điểm, `direction_mandatory` 28 điểm. Ba trong bốn là biển **chữ
nhật / mũi tên lớn**, không phải tam giác vàng → **không phải bài toán P2/4**.

**④ ~~Pha `close_mosaic` bị bỏ lỡ~~ — ✅ XONG (28/08, 1h35 trên RTX 3060)**

12 epoch fine-tune từ `best.pt` với `mosaic=0.0`, `optimizer=MuSGD`, `lr0=0.001`,
`cos_lr`, `fliplr=0.0`. Kết quả: **+1,47 mAP50 / +2,77 mAP50-95 / +4,19 recall**,
25/27 class tăng mAP50-95 (chỉ `no_vehicles` −1,4 và `no_bicycle` −0,7 tụt nhẹ).
`best.pt` rơi vào epoch 8/12.

> Lợi ích **đến chậm một epoch**: ep1 chỉ +0,08 mAP50-95, ep2 +0,83, ep8 +2,83.
> Đừng kết luận pha này vô dụng sau 1–2 epoch — xem bài học D.12.

---

## 3. `detection_yolo26s` — Xe/Người/Đèn · ✅ v2 ĐÃ XONG

**Đây là model quan trọng nhất của Tầng 1.** Nó là model duy nhất chạy **30 Hz**,
cấp đầu vào cho ByteTrack, TTC và toàn bộ Tầng 3.

| | v1 (ep18, @960) | **v2 (ep12, @1280)** |
|---|---:|---:|
| mAP50 / mAP50-95 | 0.6402 / 0.3361 | **0.6633 / 0.3539** |
| Precision / Recall | 0.665 / 0.596 | **0.680 / 0.622** |

Weights: `detection_yolo26s/weights/BEST_detection_bdd20k_v2_ep12.pt`.
Chẩn đoán v1: [`detection_yolo26s/TRAINING_REPORT.md`](detection_yolo26s/TRAINING_REPORT.md) ·
kết quả v2 đầy đủ: [`AWS_EC2_TRAINING_LOG.md` §C.2](AWS_EC2_TRAINING_LOG.md).

**Cả 7 class đều tăng cả hai chỉ số.** Nhưng phần thưởng chia KHÔNG như dự đoán:

> 🚨 **Giả thuyết "vật nhỏ" không được xác nhận.** Lý do số một để nâng `imgsz`
> 960 → 1280 là cứu đèn giao thông (85% nhỏ hơn 32 px). Đo thật thì `car` và
> `large_vehicle` — hai class **lớn nhất** — tăng nhiều nhất (+3,3 mAP50-95), còn
> `tl_yellow` gần như đứng im (**+0,15**). Cái thực sự tăng là recall của class
> **nhiều dữ liệu**, tức công của việc mở 7k → 16k ảnh, không phải của `imgsz`.

> 🚨 **`tl_yellow` đã cạn nguồn dữ liệu.** Bộ 20.000 ảnh đã chứa 3.138/3.423 box
> `tl_yellow` của **toàn bộ BDD100k** (92%). Nhân bản ×4 sau 11,9 giờ đổi lại
> +0,15 mAP50-95, recall +6,7 nhưng precision **−6,8** — model chỉ đoán liều hơn.
> Không có cách nào cứu class này bằng cấu hình; phải có **dữ liệu đèn vàng mới**.

**Việc còn lại, xếp theo giá trị:**

1. ❌ ~~Pha tắt mosaic~~ — **ĐÃ THỬ, KHÔNG ĂN.** Chạy đúng công thức đã cho biển
   báo +2,77 thì detection lại **−0,76 mAP50-95** sau 5 epoch và giảm đơn điệu →
   dừng sớm theo tiêu chí đặt trước. Nguyên nhân: chênh mAP50/mAP50-95 ở đây do
   **trần độ phân giải** (85% đèn < 32 px), không phải hộp lỏng do mosaic. Chi
   tiết: [`AWS_EC2_TRAINING_LOG.md` §C.2 + D.18](AWS_EC2_TRAINING_LOG.md).
   **Đừng thử lại** trừ khi sửa được cỡ vật thể.
2. **Dữ liệu xe máy Việt Nam** — `two_wheeler` mAP50 mới 0.592, thấp thứ nhì.
3. **Dữ liệu đèn vàng mới** — xem trên.

### Phân bố thật của BDD100k

Đếm trên **70,000 ảnh train / 1,943,204 box** (`data/raw/bdd100k_labels/100k/train/`):

| Class gốc | Box | % | Tỉ lệ so với `car` |
|---|---:|---:|---:|
| car | **714,121** | 36.75% | 1:1 |
| traffic sign | 239,961 | 12.35% | 3:1 |
| traffic light | 186,301 | 9.59% | 4:1 |
| person | 91,435 | 4.71% | 8:1 |
| truck | 30,012 | 1.54% | 24:1 |
| bus | 11,688 | 0.60% | 61:1 |
| bike | 7,227 | 0.37% | 99:1 |
| rider | 4,522 | 0.23% | 158:1 |
| **motor** | **3,002** | **0.15%** | **238:1** |
| train | 136 | 0.01% | 5251:1 |

Màu đèn giao thông:

| Màu | Box | % |
|---|---:|---:|
| green | 79,475 | 42.7% |
| **none** | **57,225** | **30.7%** |
| red | 46,178 | 24.8% |
| **yellow** | **3,423** | **1.8%** |

### 🚨 Phát hiện quan trọng nhất: BDD100k gần như không có xe máy

**`motor` chỉ 3,002 box — tỉ lệ 238:1 so với `car`.** BDD100k là dữ liệu lái xe ở
Mỹ, nơi xe máy hiếm. Ở Việt Nam xe máy là **phương tiện chủ đạo và là rủi ro lớn
nhất**.

Đây cũng giải thích câu hỏi còn treo: chênh lệch `motorcycle` 207 (yolo26s) vs 371
(yolo12s) trên video test — cả hai model đều học xe máy từ dữ liệu quá thưa.

> **Hệ quả:** BDD100k một mình **không đủ** để làm ADAS cho Việt Nam. Bắt buộc bổ
> sung dữ liệu xe máy Việt Nam. Đây là khoảng trống lớn nhất của toàn bộ kế hoạch,
> lớn hơn cả vấn đề domain của model biển báo.

### Bộ class đề xuất (7 class) — gộp có chọn lọc

| ID | Class | Gộp từ | Box (toàn bộ) | Box (subset 10%) |
|---|---|---|---:|---:|
| 0 | `person` | person + **rider** | 95,957 | 51,383 |
| 1 | `two_wheeler` | motor + bike | 10,229 | 7,259 |
| 2 | `car` | car | 714,121 | 65,205 |
| 3 | **`large_vehicle`** | **truck + bus + train** | **41,836** | 8,651 |
| 4 | `tl_red` | traffic light [red] | 46,178 | 8,180 |
| 5 | `tl_yellow` | traffic light [yellow] | 3,423 | 2,951 |
| 6 | `tl_green` | traffic light [green] | 79,475 | 10,478 |

Dataset đã sinh: `data/RoadWatch_Dataset/detection_bdd7/` — 7,000 train / 2,000 val,
154,107 box. Script: `tools/dataset_processor/prepare_bdd100k_det.py`

**Bỏ hoàn toàn `traffic light [none]`** — 57,225 box (30.7%), nhìn giống hệt ba màu
kia. Đây là nghi phạm chính gây collapse ở HydraNet Head 2. Loại khỏi nhãn, đừng để
làm background.

#### Lý do từng quyết định gộp

**✅ `truck + bus + train → large_vehicle`.** Cùng hồ sơ động học: to, che khuất tầm
nhìn, quãng phanh dài. Gộp đưa tỉ lệ 61:1 xuống **17:1** mà không mất thông tin hữu
ích nào.

**❌ KHÔNG gộp `car` vào đó.** Truck và bus khác biệt rõ về thị giác (to, vuông vức)
nên vẫn học được dù hiếm — bằng chứng: model biển báo có class `no_vehicles` chỉ
**58 ảnh train** mà đạt mAP50 **0.992**. Gộp `car` vào sẽ mất thông tin thật:

- **Ước lượng khoảng cách dự phòng** `Z ≈ f_x · W_thật / w_pixel` cần bề ngang thật:
  ô tô ~1.8m, xe tải/buýt ~2.5m
- **Cảnh báo Tầng 4** — PRD yêu cầu chỉ rõ loại: *"Xe tải phía trước"* ≠ *"Ô tô phía trước"*
- **Hành vi khác nhau** — xe buýt dừng đón khách, xe tải quãng phanh dài hơn

**✅ `rider → person`.** Rider *là* người; box `motor`/`bike` đã bắt phần phương tiện.
Tránh hai box cùng class chồng lên nhau trên một đối tượng — thứ làm ByteTrack và
TTC rối.

**✅ `motor + bike → two_wheeler`.** Dữ liệu quá thưa (3,002 + 7,227) để phân biệt
được. Khi bổ sung dữ liệu Việt Nam thì tách lại — mà lúc đó đằng nào cũng phải
train lại.

**❌ BỎ HẲN `traffic_sign`** — `sign_traffic_yolo26s` đã làm việc đó với mAP50
0.9583. Ba lý do:

1. Chiếm **17.9%** tín hiệu train của subset cho một việc thừa
2. Nếu dùng làm "cò kích hoạt" cho model biển thì hai model thành **nối tiếp** —
   detector bỏ sót biển là model biển không bao giờ được gọi. Recall của detector
   trở thành **trần cứng** cho cả nhánh biển báo. Thêm điểm hỏng để đổi lấy ~2 ms,
   không đáng.
3. **Lợi ngoài dự kiến:** biển vẫn nằm trong ảnh nhưng không có nhãn → được học như
   **background**. Model được dạy "vật chữ nhật trên cột mà không phát sáng thì
   không phải đèn giao thông", giúp giảm đúng kiểu false positive HydraNet Head 2
   từng mắc.

> Đây là ngoại lệ hiếm của nguyên tắc nhãn khuyết: bình thường class không gán nhãn
> là nguồn false negative có hại, nhưng ở đây ta **cố ý** muốn model bỏ qua biển báo.

### Dữ liệu

| Nguồn | Nơi có | Ghi chú |
|---|---|---|
| Ảnh BDD100k | S3 `bdd100k_images_100k.zip` (5.3 GB) + `data/raw/bdd100k_images_100k/` | |
| Nhãn BDD100k | **`data/raw/bdd100k_labels/100k/{train,val}/`** | ✅ đã có sẵn ở local |
| Xe máy Việt Nam | **chưa có** | 🚨 khoảng trống lớn nhất |

### Vì sao KHÔNG lo mất class COCO

Quên thảm hoạ xảy ra khi train trên dữ liệu **không chứa** class cần giữ. BDD100k
chứa tất cả class mục tiêu → train đồng thời → **không có gì để quên**.

Bạn mất 69 class COCO còn lại (giraffe, toaster...). **Đó là mất mát tốt:** báo cáo
của chính dự án cho thấy yolo26s COCO sinh `fire hydrant` 20 lần và `horse` 1 lần
trên video đường phố Việt Nam — toàn false positive. Và `car` học từ ảnh web COCO
**kém hơn** `car` học từ 100k ảnh dashcam. Đây là **nâng cấp**, không phải mất mát.

### Vì sao KHÔNG lo mất class COCO

Quên thảm hoạ xảy ra khi train trên dữ liệu **không chứa** class cần giữ. BDD100k
chứa tất cả class mục tiêu → train đồng thời → **không có gì để quên**.

Bạn mất 69 class COCO còn lại (giraffe, toaster...). **Đó là mất mát tốt:** báo cáo
của chính dự án cho thấy yolo26s COCO sinh `fire hydrant` 20 lần và `horse` 1 lần
trên video đường phố Việt Nam — toàn false positive. Và `car` học từ ảnh web COCO
**kém hơn** `car` học từ 100k ảnh dashcam. Đây là **nâng cấp**, không phải mất mát.

### Lịch train hai pha — điểm mấu chốt

| Pha | `freeze` | `lr0` | epochs | Mục đích |
|---|---|---:|---:|---|
| **1** | `10` (backbone) | 0.01 | 3–5 | Head 11 class mới học trên feature ổn định |
| **2** | **không freeze** | **0.001** | 50–80 | Toàn mạng tinh chỉnh |

Pha 1 cần thiết vì head mới khởi tạo ngẫu nhiên tạo gradient rất lớn ở epoch đầu —
đúng như đã thấy ở model biển báo (`cls = 6.527` epoch 1). Mở backbone ngay sẽ phá
feature COCO đã học tốt.

> ⚠️ **Khác hoàn toàn sai lầm HydraNet.** HydraNet đóng băng **vĩnh viễn**; đây là
> đóng băng **tạm thời rồi mở**. Bằng chứng trong repo: Head 2 (đóng băng thật)
> collapse hoàn toàn; Head 3 (vô tình không đóng băng) đạt mAP50 0.815.

> ⚠️ Đọc log xác nhận có dòng `Freezing layer 'model.0...'`. `trainer.py:352` sẽ
> **bật lại gradient** cho tham số không khớp tên `model.N.*`.

### Cấu hình đề xuất

```python
imgsz     = 960      # thoả hiệp: đèn nhỏ cần nét, nhưng phải chạy 30 Hz
batch     = 12       # T4 15GB, chỉnh để VRAM đạt 90-95%
optimizer = "auto"   # Ultralytics chọn MuSGD cho YOLO26
fliplr    = 0.5      # ✅ BẬT — khác model biển báo, xe/người đối xứng ngang
flipud    = 0.0
mosaic    = 1.0
close_mosaic = 15    # ✅ chạy hết, đừng dừng sớm như model biển báo
mixup     = 0.0
hsv_h     = 0.015    # giữ thấp: màu đèn là ngữ nghĩa
```

**`fliplr = 0.5` ở đây là ĐÚNG** — ngược với model biển báo. Xe, người, đèn giao
thông đối xứng qua trục dọc; lật ngang không đổi nhãn. Model biển báo phải tắt vì
có `no_left_turn` / `no_right_turn` riêng biệt.

### Ba cái bẫy của đèn giao thông

**① Bỏ hẳn class `none`** — 57,225 box (30.7% số đèn). Xem mục bộ class ở trên.

**② `tl_yellow` rất hiếm** — 3,423 box so với `green` 79,475 (**23:1**). Nhưng kinh
nghiệm từ model biển báo đáng mừng: `no_vehicles` chỉ 58 ảnh train mà đạt mAP50
**0.992**, vì khác biệt rõ về thị giác. Đèn vàng khác biệt rõ về **màu**. Nhiều khả
năng ổn — nhưng **phải đọc bảng per-class**, đừng tin mAP tổng.

**③ Data pruning.** BDD100k có 70k ảnh train, hàng chục nghìn ảnh không chứa nhãn
mục tiêu. Lọc bỏ ảnh rỗng, lấy mẫu 15–20k ảnh tinh hoa.

Phương pháp này đã được ghi trong `TRAINING_STRATEGY_HYDRANET.md` mục 4.2 — file
nay đã xoá khỏi working tree cùng với hướng HydraNet, nhưng **riêng phần Data
Pruning vẫn đúng và vẫn dùng được**. Xem lại bằng:

```bash
git show 02b552b:training/TRAINING_STRATEGY_HYDRANET.md
```

**Nhớ hạ ảnh xuống 960 offline** bằng `tools/dataset_processor/downscale_dataset.py`
trước khi train — ở model biển báo, việc này chuyển GPU từ 12–18% lên **100%**.

### Ước lượng công

| Bước | Thời gian |
|---|---|
| ~~Chuẩn bị dataset~~ | ✅ **xong** — `detection_bdd7/` |
| Pha 1 (5 epoch) | ~1 giờ |
| Pha 2 (60 epoch) | 10–13 giờ trên T4 |
| Đánh giá + chạy thử video | 1 giờ |

---

## 4. `yolo26s-sem` — Vùng chạy được + Vạch kẻ · ⚠️ MỘT NỬA

### Đã có

Pretrain Cityscapes, đo trên 900 frame:

| Chỉ số | Giá trị |
|---|---:|
| Latency @640 FP16 (3060) | **5.57 ms** (p95 6.52) |
| Tham số | **6.49M** |
| Tỉ lệ pixel `road` | **39.12%** |

✅ **Vùng chạy được (drivable area) dùng được NGAY, không cần train** — class `road`
cho tỉ lệ hợp lý với góc camera hành trình.

### Còn thiếu

❌ **Cityscapes 19 class KHÔNG có class vạch kẻ đường.** Vạch bị nuốt vào `road`.
Muốn có lane geometry cho cảnh báo lệch làn (LDW) thì **bắt buộc fine-tune**.

| Nguồn | Ghi chú |
|---|---|
| **BDD100k lane masks** | Đã có trên S3, cùng bộ với detection — ưu tiên |
| CULane | Điều kiện thực tế (chói sáng, bóng râm) |
| TuSimple | Dễ nhất, nhưng đường cao tốc Mỹ |

### Cấu hình đề xuất

Giữ class `road` của Cityscapes, **thêm** class `lane_marking`. Train ở `imgsz 640`
với đầu vào 640×384 (tỉ lệ ảnh đường), `lr0 = 0.001`, hai pha như mục 3.

### Giữ YOLOPv2 cho tới khi xong

[`report_yolopv2/`](report_yolopv2/) đã chạy được và cho **cả** detection, làn
đường, vùng chạy được và `depth_z` trong một lượt (3,631 frame).

**Đừng gỡ YOLOPv2 trước khi `yolo26s-sem` fine-tune xong lane.** YOLOPv2 nặng hơn
nhiều (38.9M tham số E-ELAN vs 6.49M) nên sẽ thay, nhưng nó là phương án dự phòng
đang hoạt động.

---

## 5. Ngân sách khung hình — Orin NX 16GB

Quy đổi từ số đo RTX 3060 (FP16) sang Orin NX (INT8), hệ số **≈2.06×**:

| Model | imgsz | Tần số | Đo 3060 | Ước Orin NX | Phân bổ/frame |
|---|---:|---:|---:|---:|---:|
| `detection_yolo26s` | 960 | 30 Hz | 7.69 ms | ~15.8 ms | **15.8 ms** |
| `yolo26s-sem` | 640×384 | 15 Hz | 5.57 ms | ~11.5 ms | **5.8 ms** |
| `sign_traffic_yolo26s` | 960 | 6 Hz | 7.69 ms | ~15.8 ms | **3.2 ms** |
| `yolo26s-depth` | 384 | 10 Hz | ~4 ms | ~8 ms | **2.7 ms** |
| ByteTrack + TTC + Tầng 3 | — | 30 Hz | — | CPU | **3.0 ms** |
| | | | | **Tổng** | **≈ 30.5 ms** |

Ngân sách 30 FPS = 33.3 ms → **lọt, nhưng headroom chỉ ~8%**.

**Bỏ `yolo26s-depth` khỏi đường chạy** (dùng hình học) → **27.8 ms, headroom 17%**.

> ⚠️ **Đề xuất bỏ depth này đã bị thay thế** — xem mục *"Nguyên tắc ưu tiên"* ở
> đầu tài liệu. Depth hình học cần intrinsics đã hiệu chuẩn; đo thật khi chưa hiệu
> chuẩn chỉ cho chiều sâu ở **45% vật thể**, trung vị **33.1 m**. Đổi độ chính xác
> lấy 5 ms là đi ngược ưu tiên hiện tại.

> 🌡️ **Headroom là bảo hiểm nhiệt, không phải xa xỉ.** Cabin xe Việt Nam có thể
> 45–50°C; chạy tải liên tục sẽ throttle. Đừng tiêu headroom vào việc nâng độ phân giải.

> ⚠️ Hệ số 2.06× là **ngoại suy từ spec, chưa đo trên Orin thật**. Phải export
> TensorRT INT8 rồi chạy `trtexec` trên chính thiết bị mới chốt được.

---

## 6. Thứ tự thi công

> ⚖️ Thứ tự dưới đây xếp theo ràng buộc **30 FPS là hàng rào cứng**. Ưu tiên đã
> đổi (xem mục *"Nguyên tắc ưu tiên"* ở đầu tài liệu): việc **5** (đo TensorRT
> INT8 trên Orin thật) nên **lên trước**, vì chừng nào chưa có số đo thật thì mọi
> tranh luận về ngân sách đều đứng trên hệ số 2.06× chưa kiểm chứng.

| Ưu tiên | Việc | Thời gian | Vì sao |
|---|---|---|---|
| **1** | `conf = 0.6` cho model biển báo | 1 phút | Loại cảnh báo sai nguy hiểm, gần như miễn phí |
| ~~1b~~ | ~~Pha tắt mosaic cho `detection_yolo26s` v2~~ | ❌ đã thử | Kết quả **âm** (−0,76 mAP50-95, dừng ở ep5/12). Không lặp lại — xem §3 |
| **2** | ~~**Train `detection_yolo26s`** (7 class)~~ | ✅ xong | v1 + v2 đã train xong (mAP50 0.6633) |
| **3** | Fine-tune `yolo26s-sem` cho lane | 1 ngày | LDW là tính năng cốt lõi trong PRD |
| **4** | Hiệu chuẩn intrinsics + depth hình học | 0.5 ngày | Mở khoá TTC |
| **5** | Export TensorRT INT8 + `trtexec` trên Orin | 1 ngày | Chốt ngân sách mục 5 |
| **6** | Fine-tune biển báo trên dashcam VN | 2–3 ngày | Nâng chất, không chặn |
| **7** | 🚨 **Bổ sung dữ liệu xe máy Việt Nam** | 3–5 ngày | BDD100k chỉ có 3,002 box `motor` (238:1) — không đủ cho VN |

---

## 7. Ba việc cần chốt (không phải kỹ thuật)

**① Orin Nano hay Orin NX?** Tài liệu đang mâu thuẫn:

| File | Ghi |
|---|---|
| `docs/PRD.md:7`, `docs/PROJECT_BRIEF.md:10` | Jetson Orin **Nano** |
| `docs/ARCHITECTURE.md:128`, `docs/DEPLOYMENT.md:26` | Jetson Orin **NX** |

Khác biệt đổi kết luận: **NX 16GB** đạt 30 FPS thoải mái; **Nano 8GB** (chậm ~2.5×)
chỉ ~25 FPS, phải hạ tần số mới chạm 30.

**② Sửa `ARCHITECTURE.md:129`** — "60–80 FPS | 12–15 ms" là **mục tiêu chưa kiểm
chứng**, không phải số đo. Số đo thật của HydraNet Head 2 là 39.59 ms cho *một* head
trên GPU desktop.

**③ Sửa `ARCHITECTURE.md:123`** — tuyên bố "29 nhãn chuẩn QCVN 41:2019" trong khi
dataset thực tế là biển Trung Quốc đã lọc còn **27 class**.

---

## 8. Nguyên tắc rút ra — đừng lặp lại sai lầm

| Nguyên tắc | Bằng chứng |
|---|---|
| **Không đóng băng backbone vĩnh viễn** | Head 2 (đóng băng) collapse; Head 3 (vô tình không đóng băng) mAP50 0.815 |
| **Model riêng, không head chung** | Nhãn khuyết: BDD100k không có nhãn biển, TT100K không có nhãn xe |
| **Ultralytics tiêu chuẩn, không custom trainer** | `trainer.py:352` tự bật lại gradient — mọi hack đều gặp lỗi này |
| **Đọc bảng per-class, không chỉ mAP tổng** | mAP tổng bị class đông đảo kéo lên |
| **Hạ ảnh offline trước khi train** | GPU từ 12–18% lên 100% |
| **Augmentation phải hợp ngữ nghĩa** | `fliplr` bật cho xe, tắt cho biển báo |
| **Nhìn ảnh, đừng chỉ nhìn số** | Số đếm detection không phân biệt được true/false positive |

---

## 9. Tham chiếu

- Số đo đầy đủ: [`all_report/`](all_report/)
- Dữ liệu biển báo: [`all_report/datasets/traffic_signs_vn/`](all_report/datasets/traffic_signs_vn/)
- Phân tích HydraNet thất bại: [`all_report/models/legacy-hydranet/`](all_report/models/legacy-hydranet/)
- Code model biển báo: [`head_traffic_signs_yolo26/`](head_traffic_signs_yolo26/)
- Script dữ liệu: `tools/dataset_processor/{filter_tt100k_vn,downscale_dataset}.py`
