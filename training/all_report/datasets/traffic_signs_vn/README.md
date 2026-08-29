# Dataset `traffic_signs_vn` — Xây dựng & Kiểm định

**Nguồn:** TT100K 2021 (Đại học Thanh Hoa & Tencent) · **Lọc theo:** QCVN 41:2019/BGTVT
**Script:** `tools/dataset_processor/filter_tt100k_vn.py`

---

## 1. Phát hiện nghiêm trọng: `giai_nghia.txt` giải nghĩa SAI

File `data/raw/tt100k_2021/giai_nghia.txt` do AI sinh ra (còn nguyên dòng
"Used tool: search_web" ở đầu). Đối chiếu với ảnh mẫu trong `tt100k_2021/marks/`
và crop thật từ dữ liệu, xác nhận **ít nhất 10 mã bị giải nghĩa sai**:

| Mã | `giai_nghia.txt` ghi | Hình thật cho thấy |
|---|---|---|
| **`pr40`** | Axle load limit 4 tấn | **Hết hạn chế tốc độ** (vòng xám gạch chéo) — DP.134 |
| `p11` | Cấm quay đầu + rẽ trái | **Cấm bóp còi** (hình cái còi) — P.128 |
| `p5` | Cấm người đi bộ | **Cấm quay đầu** — P.124a |
| `p23` | Cấm ô tô khách | **Cấm rẽ trái** — P.123a |
| `p19` | Cấm đỗ ngày chẵn/lẻ | **Cấm rẽ phải** — P.123b |
| `p12` | Cấm bóp còi | **Cấm mô tô** — P.104 |
| `p10` | Cấm rẽ trái và phải | **Cấm vượt** (hai ô tô) — P.125 |
| `w13` | Chỗ ngoặt nguy hiểm | **Đường giao nhau** — W.205 |
| `ip` | Nơi đỗ xe | **Người đi bộ sang ngang** — I.423 |
| `pg` | Trạm kiểm soát | **Nhường đường** (让) |

**Hậu quả:** dataset cũ `traffic_signs_filtered` có class tên `axle_load_limit`
(282 box) mà thực chất là biển "hết hạn chế tốc độ". Train theo tên đó thì Tầng 3
ra quyết định **sai hoàn toàn** — nhầm "hết giới hạn tốc độ" thành "giới hạn tải trọng".

Ảnh minh chứng: [`figures/top56_marks.jpg`](../../figures/top56_marks.jpg),
[`figures/ambiguous_crops.jpg`](../../figures/ambiguous_crops.jpg)

---

## 2. So sánh bộ cũ và bộ mới

| | Cũ `traffic_signs_filtered` | Mới `traffic_signs_vn` |
|---|---:|---:|
| Ảnh | 8,959 | **10,102** (+13%) |
| Box | 23,219 | **24,870** (+7%) |
| Class khai báo | 38 | **27** |
| **Class chết (0 box)** | **6** | **0** |
| Class hiếm nhất | 30 (`ps`) | **76** (`no_vehicles`) |
| Mất cân bằng | 219:1 | **91:1** |
| Val split | 33.3% | 20% |
| Box vượt biên | 53 | **0** (đã clip) |
| Rò rỉ train/val | 0 | 0 |

Tăng dữ liệu **dù đã loại biển Trung Quốc** là nhờ dùng thêm split `other/` của
TT100K (2,336 box) mà bộ lọc cũ bỏ qua.

Bộ cũ khai báo `nc=38` nhưng 6 class (`io`, `mr`, `pnl`, `pnr`, `pnu`, `wo`) có
**0 box** — model cấp 6 kênh đầu ra vĩnh viễn không thể học.

---

## 3. Tiêu chí lọc

**Giữ:** biển có pictogram trùng hoặc gần trùng QCVN 41:2019.

**Loại có chủ đích (9 nhóm):**

| Mã | Lý do |
|---|---|
| `ps` | Bát giác chữ Hán **停**; Việt Nam dùng STOP/DỪNG LẠI chữ Latin |
| `pg` | Tam giác ngược chữ Hán **让** |
| `w30` | Tam giác chữ Hán **慢** (chậm) |
| `p18` | Cấm xe ba bánh **三轮汽车**, kèm chữ Hán |
| `p13`, `p27`, `p1`, `pcl` | Không có tương đương QCVN rõ ràng |
| `pw*` | Hạn chế chiều ngang — chỉ ~40 box, quá hiếm |

**Gộp theo tiền tố** (nội dung số để OCR đọc sau, model chỉ học hình dáng):
`pl*`→`speed_limit`, `il*`→`min_speed_limit`, `pr*`→`end_speed_limit`,
`ph*`→`height_limit`, `pm*`→`weight_limit`.

**Ngưỡng:** class dưới 60 box bị loại.

Bảng 27 class kèm ảnh: [`figures/vn_classes.jpg`](../../figures/vn_classes.jpg)

---

## 4. Kiểm định

| Kiểm tra | train | val |
|---|---:|---:|
| Ảnh ↔ nhãn khớp 1:1 | 8,082 | 2,020 |
| Sai format | **0** | **0** |
| Class ID ngoài dải | **0** | **0** |
| Box suy biến (w/h = 0) | **0** | **0** |
| Nhãn rỗng / mồ côi | **0** | **0** |
| **Rò rỉ train↔val** | **0 ảnh trùng** | |

Ultralytics xác nhận khi scan: **0 corrupt, 0 background**.

---

## 5. Hạ độ phân giải: 2048 → 1280

`tools/dataset_processor/downscale_dataset.py`

| | Trước | Sau |
|---|---:|---:|
| Dung lượng | 10.69 GB | **3.42 GB** (32%) |
| Kích thước ảnh | 2048×2048 | 1280×1280 |

**Nhãn YOLO đã chuẩn hoá (cx, cy, w, h là tỉ lệ 0–1) nên đổi kích thước ảnh KHÔNG
cần sửa toạ độ** — chỉ copy nguyên file `.txt`. Dùng `INTER_AREA` (trung bình
vùng) vì đó là phép nội suy đúng cho thu nhỏ.

### Kiểm chứng: hạ ảnh gần như không mất gì

[`figures/downscale_compare.jpg`](../../figures/downscale_compare.jpg)

| Class | Cỡ @1280 | Nhận xét |
|---|---:|---|
| `end_speed_limit` | 49px | "40" và gạch chéo rõ nguyên |
| `speed_limit` | 25px | Số "30" đọc được |
| `no_entry` | 16px | Vòng đỏ gạch ngang rõ |
| `direction_mandatory` | 15px | Mũi tên xanh rõ |
| `w_pedestrian` | 12px | Chỉ còn tam giác vàng — **nhưng ở 2048 cũng đã nhoè** |

Pictogram còn đọc được ở 2048 thì ở 1280 vẫn đọc được. **Nút thắt không nằm ở việc
hạ ảnh mà ở chính độ phân giải gốc của biển ở xa.**

### Tác dụng thật của việc hạ ảnh

Không phải rút ngắn thời gian, mà **chuyển nút thắt từ CPU sang GPU**:

| | Trước (2048px) | Sau (1280px) |
|---|---:|---:|
| GPU utilization | 12–18% | **100%** |
| Scan nhãn | rất chậm | **494 it/s** |

---

## 6. Hạn chế còn tồn tại

### Domain sai — đây là vấn đề lớn nhất

TT100K là **ảnh street-view panorama 2048×2048 của Trung Quốc**, không phải camera
hành trình: FOV siêu rộng, méo thùng, **hướng nhìn tuỳ ý** (có khung nhìn ngang qua
ngã tư), thấy cả **bóng giàn camera** trên mặt đường và nóc xe khảo sát.

Camera hành trình có FOV 60–90°, hướng trước cố định, biển tiến thẳng vào và to dần.

Bộ lọc đã sửa **taxonomy**; **phân bố ảnh** thì chưa và không thể sửa bằng cách lọc.

### Nhãn khuyết nội bộ

9 nhóm biển bị loại có chủ đích vẫn **hiện diện trong ảnh mà không có nhãn** —
nguồn false negative nhẹ. Chấp nhận được vì số lượng nhỏ.

### Một quyết định nên xem lại

`p6` (cấm xe đạp) và `pbp` (cấm người đi bộ **và** xe đạp) đang bị gộp chung thành
`no_bicycle`. Ở QCVN đây là hai biển khác nhau — P.110a và P.112. Tách thì `pbp`
chỉ còn 96 box. Sửa ở dict `DIRECT` trong `filter_tt100k_vn.py`.

---

## 7. Bộ dữ liệu biển báo Việt Nam để fine-tune

Không có bộ nào vừa lớn, vừa công khai, vừa đúng domain dashcam.

| Bộ | Quy mô | Class | Nguồn ảnh | Ghi chú |
|---|---|---|---|---|
| **Zalo AI Challenge 2020** | 5,086 ảnh / 10,892 box | 7 nhóm lớn | Google Street View VN | Lớn nhất, dễ lấy nhất |
| **VTSDB100** | ? | 100 | Quay tại TP.HCM | Sát nhất — cần liên hệ tác giả |
| Vietnamese Traffic Signs | 1,170 ảnh | 29 | 626×1622 | Có thể là bản gán nhãn lại của Zalo |
| Mapillary MTSD | 100K toàn cầu | 300–400 | Street-level | CC-BY-SA, độ phủ VN chưa rõ |

**Zalo 2020** hợp nhất: cách nhóm 7 class khớp đúng thiết kế "detect hình dáng +
OCR nội dung" trong `ARCHITECTURE.md`. Hai cảnh báo: **vẫn là Street View** (không
phải dashcam), và **vật thể cực nhỏ** — phần lớn dưới 10×10 px, class "cấm đi ngược
chiều" có diện tích trung bình chỉ 0.06% khung hình.

### Khuyến nghị

1. Giữ TT100K đã lọc làm **pretrain**
2. **Zalo 2020** làm tập fine-tune chính
3. **Tự gán nhãn 500–1,000 frame dashcam của chính dự án** — bước không thể tránh

### ⚠️ Chốt taxonomy trước khi tải thêm dữ liệu

Ba taxonomy đang mâu thuẫn:

| Nguồn | Số class |
|---|---|
| Dataset hiện tại | **27** |
| `docs/ARCHITECTURE.md:123` tuyên bố | **29** theo QCVN 41:2019 |
| Zalo 2020 | **7** nhóm lớn |

`ARCHITECTURE.md` đang tuyên bố tuân thủ QCVN 41:2019 nhưng dataset gốc là **biển
Trung Quốc**. Cần sửa lời tuyên bố hoặc bổ sung dữ liệu VN.
