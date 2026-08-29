# sem_yolo26s — Vùng chạy được + Vạch kẻ đường (4 class)

**Trạng thái:** ✅ **Hoàn tất** — dừng chủ động ở epoch 13/25 pha 2 · **Ngày:** 28/08/2026

Chạy **15 Hz**, cấp vùng chạy được cho Tầng 3 và biên làn cho Cut-in Detection ở Tầng 2.

---

## 1. Class

```
0 = background
1 = drivable_direct       làn đang đi
2 = drivable_alternative  làn có thể chuyển sang
3 = lane_marking          vạch kẻ đường (vẽ ĐÈ lên drivable)
```

### Vì sao KHÔNG giữ nguyên class `road` của Cityscapes

Đo thực tế trên cùng ảnh BDD100k:

| | Tỉ lệ pixel |
|---|---:|
| `yolo26s-sem` class `road` (Cityscapes, zero-shot) | **32.7%** |
| BDD100k `drivable` (direct + alternative) | **21.0%** |

Cityscapes rộng gấp **1.6 lần** vì hai bên trả lời hai câu hỏi khác nhau:

- **Cityscapes `road`** = *"pixel này có phải mặt đường không"* — phủ cả làn ngược
  chiều, lề, gầm xe đỗ
- **BDD `drivable`** = *"xe tôi có được đi vào đây không"* — chỉ làn của mình và
  làn chuyển sang được

**Tầng 2 (Cut-in Detection) cần định nghĩa thứ hai** — nó tính giao cắt giữa quỹ
đạo xe lân cận và **biên làn của mình**. Với `road` của Cityscapes thì không biết
đâu là làn của mình.

Ảnh so sánh: [`figures/sem_vs_bdd.jpg`](../../figures/sem_vs_bdd.jpg)

> Ngoài ra, head 19 class Cityscapes phải **dựng lại** thành 4 class dù thế nào —
> không thể "chỉ thêm một class". Đằng nào cũng train lại head, vậy train đúng bộ
> class mình cần luôn.

---

## 2. Cấu hình

| Tham số | Giá trị |
|---|---|
| Kiến trúc | `yolo26s-sem` 6.49M tham số (`nc=19 → nc=4`, transfer 360/364) |
| Khởi tạo | `yolo26s-sem.pt` Cityscapes |
| Dữ liệu | `sem_bdd4` — 5,998 train / 1,500 val |
| imgsz / batch / workers | 640 / 8 / **4** |
| Phần cứng | **Máy local**, RTX 3060 12GB |
| Loss | CrossEntropy + Dice, **class weight tự tính theo tần suất pixel** |

| Pha | `freeze` | `lr0` | epochs |
|---|---|---:|---:|
| 1 | `10` | 0.01 | 3 |
| 2 | **không** | **0.001** | 25 (dừng ở 13) |

### Augmentation riêng cho segmentation mặt đường

**`mosaic = 0.0`** — ghép 4 ảnh khác nhau **phá vỡ hình học camera**. Class
`drivable_direct` ("làn CỦA TÔI") chỉ có nghĩa trong phối cảnh của **một** camera
duy nhất; mosaic làm khái niệm đó vô nghĩa.

**`fliplr = 0.5`** — an toàn: đổi bên trái/phải nhưng "làn đang đi" vẫn là làn đang
đi, "làn khác" vẫn là làn khác. Class không phụ thuộc bên.

---

## 3. Đường hội tụ

| Pha | Epoch | ce | dice | mIoU | pixAcc |
|---|---:|---:|---:|---:|---:|
| 1 | 1 | 0.2822 | 0.4186 | 0.5390 | 0.9086 |
| 1 | 3 | 0.1915 | 0.2972 | 0.5937 | 0.9244 |
| 2 | 1 | 0.1838 | 0.2843 | 0.6109 | 0.9299 |
| 2 | 5 | 0.1537 | 0.2487 | 0.6278 | 0.9341 |
| 2 | 10 | 0.1365 | 0.2268 | 0.6367 | 0.9377 |
| 2 | **13** | 0.1313 | 0.2174 | **0.6412** | **0.9384** |

> ✅ **mIoU KHÔNG sụp khi mở backbone** (0.5937 → 0.6109). Backbone Cityscapes đã
> hiểu mặt đường rất tốt nên chuyển sang định nghĩa drivable của BDD rất nhanh.

**Dừng chủ động ở epoch 13/25** theo yêu cầu. mIoU vẫn đang lên nhẹ — chạy hết 25
epoch có thể thêm ~0.01.

---

## 4. Đánh giá per-class (val)

**Tổng thể: mIoU `0.6412` · pixel accuracy `0.9383`**

| Class | IoU | Tỉ lệ pixel |
|---|---:|---:|
| `background` | 0.9567 | 82.1% |
| **`drivable_direct`** | **0.7312** | 11.1% |
| `drivable_alternative` | 0.5900 | 4.4% |
| **`lane_marking`** | **0.2868** | 2.4% |

### `lane_marking` IoU 0.2868 KHÔNG có nghĩa là hỏng

Đo sâu trên 150 ảnh val:

| | |
|---|---:|
| Precision | 0.3968 |
| **Recall** | **0.5341** |
| Độ dày dự đoán / nhãn thật | **1.35×** |
| **Precision khi cho lệch 2 px** | **0.6431** |

Con số cuối là chìa khoá: **cho phép sai lệch 2 pixel thì precision nhảy từ 0.40
lên 0.64**. Model **tìm đúng chỗ có vạch, nhưng vẽ dày hơn 1.35 lần và lệch vài
pixel**.

IoU rất khắc nghiệt với cấu trúc mảnh: đường rộng 2 px vẽ dày gấp đôi nhưng canh
đúng tâm thì IoU đã chỉ còn 0.5.

**Nguyên nhân:** train ở `imgsz=640` trong khi ảnh gốc 1280×720 — vạch rộng 3 px
chỉ còn ~1.5 px, dưới khả năng biểu diễn của decoder.

**Cách sửa gốc rễ:** train lại ở `imgsz=960`. Với 14 GB RAM cần `batch=4, workers=2`.

**Cách dùng tạm:** với LDW bạn cần **vị trí** vạch, không cần độ dày chính xác.
Skeletonize dải dày thành đường tâm rồi fit đường cong — recall 0.53 đủ để làm việc đó.

Ảnh so sánh nhãn thật vs dự đoán: [`figures/sem_eval_compare.jpg`](../../figures/sem_eval_compare.jpg)

---

## 5. Chạy trên video Việt Nam — chuyển miền RẤT TỐT

`test_video3.mp4`, 900 frame:

| | |
|---|---:|
| Latency mean / p95 | **5.30 / 5.72 ms** |
| FPS lý thuyết | 188.8 |

Làn ego bám đúng và ổn định qua toàn đoạn, kể cả khi có xe che phía trước. Làn bên
xuất hiện đúng chỗ khi đường mở rộng.

**Khác hẳn model biển báo.** Model này train **hoàn toàn trên đường Mỹ** nhưng hoạt
động tốt trên đường Việt Nam. Lý do: hình học mặt đường và phối cảnh camera hành
trình **giống nhau ở mọi quốc gia** — nhựa đường, vạch kẻ, phối cảnh hình thang.
Biển báo thì phụ thuộc quy chuẩn từng nước.

### Một khác biệt cần chú ý cho Tầng 3

| Class | Val BDD100k | Video Việt Nam |
|---|---:|---:|
| background | 82.3% | **90.6%** |
| drivable_direct | 11.0% | **4.65%** |

Vùng chạy được **nhỏ hơn hẳn** — video Việt Nam có dải phân cách, cây xanh chiếm
nhiều khung hình, và xe chạy sát đuôi xe trước. Đây là đặc điểm giao thông chứ
không phải model sai, nhưng **logic tính khoảng trống an toàn ở Tầng 3 cần tính
đến việc này**.

Ảnh: [`figures/sem_video3.jpg`](../../figures/sem_video3.jpg)

---

## 6. ⚠️ Bẫy dữ liệu quan trọng

Dùng **`data/raw/bdd100k_drivable_maps/labels/`**, **KHÔNG** dùng
`data/RoadWatch_Dataset/masks_drivable/`.

Bản đã trích bị **cộng lệch 1** (gốc 0→1, 1→2, 2→0) nên giá trị `1` lại là **nền**
chứ không phải làn đang đi. Phát hiện được nhờ vẽ overlay: màu xanh lá phủ cả bầu
trời và nhà cửa.

Tên file gốc có hậu tố **`_drivable_id`**; ảnh jpg thì không.

Vạch kẻ vẽ **ĐÈ lên** drivable vì **46% pixel vạch nằm ngoài vùng drivable** (mask
gộp cả `lane/road curb` và `lane/crosswalk`) — nên `lane_marking` phải là class độc
lập, không phải class con.

---

## 7. File

```
sem_yolo26s/
├── training/phase1_results.csv    # 3 epoch, backbone đóng băng
├── training/phase2_results.csv    # 13 epoch
├── training/phase2_args.yaml
├── evaluation/eval_val.json       # IoU 4 class
└── inference/test_video3_sem_report.json
```

**Weights:** `training/sem_yolo26s/weights/BEST_sem_bdd4_ep13.pt` (epoch 13, fitness 0.6412)
**Code:** `training/sem_yolo26s/{train,evaluate,predict}.py`
**Dữ liệu:** `data/RoadWatch_Dataset/sem_bdd4/` — script `tools/dataset_processor/prepare_bdd100k_sem.py`
