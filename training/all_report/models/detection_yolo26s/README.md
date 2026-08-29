# detection_yolo26s — Xe / Người / Đèn giao thông (7 class)

**Trạng thái:** 🔄 **Đang train trên EC2** (pha 2, epoch 36/60) · **Cập nhật:** 28/08/2026

Model chạy **30 Hz** — model duy nhất chạy full tần số, cấp đầu vào cho ByteTrack,
TTC và toàn bộ Tầng 3. Đây là model quan trọng nhất của Tầng 1.

---

## 1. Cấu hình

| Tham số | Giá trị |
|---|---|
| Kiến trúc | `yolo26s`, 7 class (`nc=80 → nc=7`, transfer 708/708 item) |
| Khởi tạo | `yolo26s.pt` COCO, **full fine-tune hai pha** |
| Dữ liệu | `detection_bdd7` — 7,000 train / 2,000 val, 154,107 box |
| imgsz / batch | 960 / 16 |
| Optimizer | **MuSGD tường minh** (xem mục 4) |
| Phần cứng | AWS EC2 `g4dn.2xlarge`, Tesla T4 15GB |
| Nhịp | ~4.6 phút/epoch |

### Hai pha

| Pha | `freeze` | `lr0` | epochs | `close_mosaic` |
|---|---|---:|---:|---|
| 1 | `10` (backbone) | 0.01 | 5 | 0 |
| 2 | **không** | **0.001** | 60 | 15 |

Xác minh freeze hoạt động: log có `Freezing layer 'model.0...'` → `'model.9...'`,
và **0 dòng** `setting 'requires_grad=True' for frozen layer`.

---

## 2. Đường hội tụ

**Pha 1 — backbone đóng băng:**

| Epoch | mAP50 | mAP50-95 |
|---:|---:|---:|
| 1 | 0.5048 | 0.2567 |
| 3 | 0.5534 | 0.2781 |
| 5 | **0.5912** | 0.3018 |

mAP50 đạt **0.50 ngay epoch 1** với backbone còn khoá — feature COCO chuyển sang
domain lái xe rất tốt (cả hai đều là ảnh tự nhiên chứa xe và người).

**Pha 2 — mở toàn bộ:**

| Epoch | mAP50 | mAP50-95 |
|---:|---:|---:|
| 7 | 0.6196 | 0.3243 |
| **18** | 0.6393 | **0.3358** ← `best.pt` |
| **23** | **0.6403** ← đỉnh mAP50 | 0.3352 |
| 26 | 0.6383 | 0.3346 |

> ✅ **mAP50 KHÔNG sụp khi mở backbone** (0.5912 → 0.6196). Đây là điều thiết kế hai
> pha sinh ra để tránh, và nó đã qua an toàn.

> ⚠️ `best.pt` là **epoch 18**, không phải epoch 23. Ultralytics chọn theo
> **mAP50-95**, không theo mAP50.

---

## 3. Đánh giá per-class (val, imgsz 960)

**Tổng thể: mAP50 `0.6402` · mAP50-95 `0.3361` · P `0.665` · R `0.596`**

| Class | P | R | mAP50 | mAP50-95 | Box train |
|---|---:|---:|---:|---:|---:|
| `car` | 0.805 | 0.692 | 0.786 | 0.494 | 65,205 |
| `person` | 0.757 | 0.645 | 0.731 | 0.377 | 51,383 |
| `tl_green` | 0.665 | 0.698 | 0.709 | 0.294 | 10,478 |
| **`large_vehicle`** | 0.675 | 0.674 | 0.706 | **0.501** | 8,651 |
| `two_wheeler` | 0.659 | 0.537 | 0.587 | 0.296 | 7,259 |
| `tl_red` | 0.636 | 0.527 | 0.579 | 0.224 | 8,180 |
| **`tl_yellow`** | 0.459 | 0.399 | **0.383** | 0.166 | 2,951 |

### Quyết định gộp `truck+bus+train` đã được chứng minh đúng

`large_vehicle` chỉ có **8,651 box** nhưng đạt **mAP50-95 0.501 — cao nhất bảng**,
vượt cả `car` (65,205 box, 0.494). Xe to, hình dáng đặc trưng nên dễ khoanh box
chính xác.

Nếu gộp cả `car` vào như phương án ban đầu, sẽ đánh mất chính lợi thế này, cộng với
mất thông tin bề ngang thật (ô tô 1.8m vs xe tải 2.5m) cần cho ước lượng khoảng cách.

### `tl_yellow` yếu — và lần này dự đoán ĐÚNG

Khác với model biển báo (nơi dự đoán class hiếm sẽ hỏng đã **sai** — `no_vehicles`
58 ảnh train mà đạt 0.992), ở đây `tl_yellow` thật sự yếu.

Lý do: đèn vàng **không khác biệt về hình dáng** với đỏ/xanh, chỉ khác **màu ở một
vùng vài pixel**. Đó là kiểu hiếm khó hơn hẳn so với "vòng tròn đỏ rỗng độc nhất".

**Quy luật:** mất cân bằng không giết class hiếm *nếu class đó khác biệt về thị
giác*. `tl_yellow` không thoả điều kiện đó.

### Cả ba class đèn: mAP50 khá nhưng mAP50-95 thấp

0.166–0.294 so với mAP50 0.383–0.709. Nghĩa là **phát hiện được nhưng khoanh box
lệch** — hợp lý với vật thể chỉ vài chục pixel. Điều này cũng làm tracker khó ghép
giữa các frame (xem [`../../temporal_stability.md`](../../temporal_stability.md)).

---

## 4. Bẫy đã gặp: `optimizer=auto` ghi đè `lr0`

`ultralytics/engine/trainer.py:1113`:

```python
name, lr, momentum = ("MuSGD", 0.01, 0.9) if iterations > 10000 else ("AdamW", lr_fit, 0.9)
```

| | Iteration | Auto chọn | Ý định |
|---|---:|---|---|
| Pha 1 | 2,187 | AdamW lr 0.000909 | 0.01 |
| Pha 2 | 26,250 | MuSGD lr **0.01** | **0.001** |

Pha 2 sẽ chạy LR **gấp 10 lần** trên backbone vừa mở — đúng kịch bản phá feature
COCO mà hai pha sinh ra để tránh.

**Bắt được nhờ chạy smoke test local trước khi đẩy lên AWS.** Sửa bằng cách đặt
`optimizer="MuSGD"` tường minh ở cả hai pha.

---

## 5. 🚨 Hạn chế lớn nhất: `two_wheeler` chủ yếu là XE ĐẠP

BDD100k: `bike` 7,227 vs `motor` 3,002 — **70% là xe đạp**, và là xe đạp Mỹ.
Ảnh kiểm chứng [`figures/bdd8_two_wheeler.jpg`](../../figures/bdd8_two_wheeler.jpg)
cho thấy người đạp xe ở New York, không phải xe máy Việt Nam.

Tỉ lệ `motor : car` trong BDD100k là **238:1** — tệ hơn nhiều so với `truck` (24:1)
hay `bus` (61:1). BDD100k quay ở Mỹ, nơi xe máy hiếm.

Ở Việt Nam xe máy là **phương tiện chủ đạo và là rủi ro lớn nhất**. Đây là **khoảng
trống lớn nhất của toàn bộ Tầng 1** — lớn hơn cả vấn đề domain của model biển báo.

→ Model này là **pretrain**, chưa phải bản xuất xưởng.

---

## 6. File

```
detection_yolo26s/
├── training/phase1_results.csv   # 5 epoch, backbone đóng băng
├── training/phase2_results.csv   # pha 2, cập nhật tới epoch mới nhất
├── training/phase2_args.yaml     # cấu hình gốc Ultralytics
└── evaluation/eval_val.json      # bảng 7 class
```

**Weights:** `training/detection_yolo26s/weights/`
- `BEST_detection_bdd7_ep18.pt` ⭐ bản chính thức (fitness 0.3358)
- `last_detection_bdd7_ep30.pt`
- `phase1_detection_bdd7_ep5.pt` (cuối pha 1)

**Code:** `training/detection_yolo26s/{train,evaluate,predict}.py`
**Dữ liệu:** `data/RoadWatch_Dataset/detection_bdd7/`
