# Nhật ký Huấn luyện & Bàn giao Bối cảnh — Tầng 1

**Cập nhật:** 28/08/2026 (bổ sung: Tầng 1 hợp nhất, ByteTrack, OCR biển báo, Docker)
**Mục đích:** Tài liệu này viết cho **người hoặc AI tiếp quản dự án**. Nó ghi lại
không chỉ *đã làm gì* mà cả *vì sao*, và những sai lầm đã mắc để không lặp lại.

> 📌 Đọc kèm: [`LAYER1_MODEL_PLAN.md`](LAYER1_MODEL_PLAN.md) (kế hoạch) và
> [`all_report/`](all_report/) (số đo đầy đủ).

---

## PHẦN A — Bối cảnh: dự án đã đổi hướng

### A.1. Hướng cũ (HydraNet) đã bị BỎ

Trước 27/08/2026, dự án đi theo `TRAINING_STRATEGY_HYDRANET.md`: một backbone
YOLOv12 **đóng băng vĩnh viễn**, train từng Head riêng, cuối cùng gộp trọng số.

**Hướng này đã bị bỏ vì có bằng chứng nó hỏng.** File chiến lược đó đã xoá khỏi
working tree (còn trong commit `02b552b`).

Bằng chứng:

| | |
|---|---|
| Head 2 (đèn) train 17 giờ trên T4 | Chạy lên `test_video3.mp4` (5,402 frame) cho **238 detection, 100% là class `red`** — 0 vàng, 0 xanh |
| Trong khi tập train có | `green` là class **NHIỀU NHẤT** (15,963 box) |
| YOLOv12s COCO **không train gì** | **395 traffic light chỉ trong 70 giây đầu** cùng video |
| Latency Head 2 | **39.59 ms** cho *một* head trên GPU desktop (yêu cầu: 33.3 ms cho **toàn bộ** Tầng 1) |

**Nguyên nhân gốc** — `ultralytics/engine/trainer.py:352-357`:

```python
elif not v.requires_grad and v.dtype.is_floating_point:
    LOGGER.warning(f"setting 'requires_grad=True' for frozen layer '{k}'. ...")
    v.requires_grad = True
```

`BaseTrainer` **bật lại gradient** cho mọi tham số `requires_grad=False` không khớp
tên `model.N.*`.

- **Head 3** đăng ký encoder là `self.backbone` → **KHÔNG hề bị đóng băng** → mAP50 0.815
- **Head 2** đã sửa lỗi này → **thực sự bị đóng băng** → collapse

**Head 3 tốt vì không bị freeze. Head 2 tệ vì bị freeze.** Đó là phản chứng trực
tiếp cho nguyên tắc số 1 của chiến lược cũ.

Chi tiết: [`all_report/models/legacy-hydranet/`](all_report/models/legacy-hydranet/)

### A.2. Hướng hiện tại: 4 model YOLO26 tiêu chuẩn

Không custom trainer, không hijack `get_model`, không đóng băng vĩnh viễn, không
gộp trọng số.

| Model | Nhiệm vụ | Trạng thái | Tần số |
|---|---|---|---|
| `yolo26s-depth` | Chiều sâu | ✅ Zero-shot, không cần train | 10 Hz |
| `sign_traffic_yolo26s` | Biển báo 27 class | ✅ Xong (mAP50 **0.9583** sau pha tắt mosaic) | 6 Hz |
| `detection_yolo26s` | Xe/người/đèn 7 class | ✅ v2 xong (mAP50 **0.6633**) | **30 Hz** |
| `sem_yolo26s` | Drivable + vạch kẻ 4 class | ✅ Xong (mIoU 0.6412) | 15 Hz |

Ngoài bốn model, đã dựng thêm **Tầng 1 hợp nhất chạy được** (mục C.5), **Tầng 2
ByteTrack** (mục C.6) và **OCR đọc số trên biển báo** (mục C.7).

> ⚖️ **Ưu tiên đã đổi (28/08):** *độ chính xác trước, độ trễ sau.* Nhiều kết luận
> trong tài liệu này viết khi còn coi ngân sách 33.3 ms là hàng rào cứng. Xem mục
> *"Nguyên tắc ưu tiên"* ở đầu [`LAYER1_MODEL_PLAN.md`](LAYER1_MODEL_PLAN.md).

---

## PHẦN B — Hạ tầng

### B.1. Máy local

| | |
|---|---|
| GPU | RTX 3060 12GB |
| **RAM** | **14 GB — đây là nút thắt, không phải GPU** |
| Python | ⚠️ **BẮT BUỘC `/usr/bin/python3.14`** |

> ⚠️ **Bẫy môi trường:** venv `edge_agent/.venv` thường đang active nhưng **không có
> ultralytics**. Bộ đầy đủ (ultralytics 8.4.129, torch 2.13.0+cu130, cv2 5.0.0) nằm ở
> `~/.local/lib/python3.14/site-packages`, và venv chặn nó qua `ENABLE_USER_SITE=False`.
> Luôn gọi `/usr/bin/python3.14` tường minh.

> ⚠️ `tmux` **chưa cài** trên local. Dùng `setsid nohup ... &` để tiến trình sống sót
> khi phiên kết thúc — `nohup` một mình **không đủ** (chỉ chặn SIGHUP, không tách
> process group).

> ⚠️ PEP 668: `pip install` bị chặn (`externally-managed-environment`). Cần
> `sudo apt install python3-<pkg>` hoặc `--break-system-packages`.

### B.2. AWS EC2

| | |
|---|---|
| Instance | `i-07740dd1e7fa4675e` (`train_model`), `g4dn.2xlarge` |
| IP | `13.229.249.54` |
| GPU / CPU / RAM | Tesla T4 15GB / 8 vCPU / 30GB |
| Đĩa nhanh | `/opt/dlami/nvme` (194 GB trống) — **ephemeral, mất khi Stop instance** |
| Python | `python3` hệ thống, torch 2.6.0+**cu124**, ultralytics 8.4.130 |
| `tmux` | ✅ có |

```bash
ssh -t -i "/run/media/t9/Data/in_in/key aws/RoadWatch-key-01.pem" \
  -o StrictHostKeyChecking=no ubuntu@13.229.249.54 "tmux attach -t det"
```

> ⚠️ **Phải dùng cu124, KHÔNG dùng cu13x.** Bản ghi trước đã gặp lỗi
> `Invalid handle. Cannot load symbol cublasLtCreate` với nhân CUDA 13.

> ⚠️ **Instance KHÔNG có IAM role** → `aws s3 cp` báo `Unable to locate credentials`.
> Hiện đang vòng qua bằng `rsync` trực tiếp. Nên gắn `AmazonS3ReadOnlyAccess` khi rảnh.
>
> 🚨 **Hệ quả nặng hơn dự tính (29/08):** không có credential ở BẤT KỲ đâu — máy
> local không có `awscli`/`boto3`/`~/.aws`, EC2 có `awscli` nhưng không có role
> (IMDS `iam/security-credentials/` trả 404). Nên **không thể Stop instance qua
> API**. Cách duy nhất từ xa là `sudo shutdown -h now` từ bên trong, mà kết quả
> của nó phụ thuộc `InstanceInitiatedShutdownBehavior` — `stop` (mặc định) thì an
> toàn, `terminate` thì **xoá luôn instance và root volume**, và không đọc được
> thuộc tính đó nếu không có credential. Gắn IAM role không chỉ để tiện S3, mà để
> **tự tắt được máy**.

#### Lưu trữ trước khi dừng máy (29/08)

Đã `rsync` về repo, bỏ các `epoch*.pt` trung gian (chỉ dùng để resume):

| nguồn trên EC2 | đích trong repo | dung lượng |
|---|---|---:|
| `detection_yolo26s/runs/{phase1,phase2,phase2_v2,phase2_v2_nomosaic}` | `detection_yolo26s/runs_ec2/` | 253 MB |
| `training/runs/signs_t4` | `head_traffic_signs_yolo26/runs_ec2/signs_t4/` | 117 MB |
| `~/runs/hydranet_head2_pilot_v2` | `training/runs_ec2_hydranet_head2_pilot_v2/` | 7,5 MB |
| `~/*.log`, `~/run_v2_nomosaic.sh` | `training/runs_ec2_logs/ec2_logs.tar.gz` | 1,2 MB |
| `dataset.yaml` ×3 + `train_list.txt` | `detection_yolo26s/runs_ec2/dataset_manifests/` | 810 KB |

`best.pt` của v2 và của signs_t4 đã đối chiếu **md5 khớp** với hai bản đã promote
vào `weights/`.

**KHÔNG tải bộ ảnh trên `/opt/dlami/nvme`** (ephemeral, sẽ mất khi Stop): cả ba bộ
đều tái tạo được từ script trong `tools/dataset_processor/`. Riêng
`detection_bdd20k/train_list.txt` — danh sách đã nhân bản `tl_yellow` ×4 — thì
**đã lưu**, vì nó là thành phần chính xác của tập train, không chỉ là tham số.

> ⚠️ **Đừng dùng `pkill -f 'train.py'` qua SSH** — chuỗi lệnh SSH của chính bạn cũng
> chứa "train.py" nên sẽ tự cắt kết nối. Dùng `tmux kill-session` hoặc kill theo PID.

---

## PHẦN C — Từng model

### C.1. `sign_traffic_yolo26s` — Biển báo ✅ XONG (đã qua pha tắt mosaic)

**Kết quả:** mAP50 **0.9583**, mAP50-95 **0.7394**, **25/27** class ≥ 0.90.

Weights: `head_traffic_signs_yolo26/weights/BEST_signs_vn27_nomosaic_ep8.pt`
(bản cũ giữ lại đối chứng: `BEST_signs_vn27_ep21.pt` — 0.9436 / 0.7117)

**Dữ liệu:** TT100K lọc theo QCVN 41 → `data/RoadWatch_Dataset/traffic_signs_vn/`
(10,102 ảnh, 24,870 box, 27 class). Script: `tools/dataset_processor/filter_tt100k_vn.py`

**Phát hiện quan trọng khi làm dữ liệu:** file `data/raw/tt100k_2021/giai_nghia.txt`
do AI sinh ra và **giải nghĩa sai ít nhất 10 mã**. Nghiêm trọng nhất: `pr40` được
ghi là "axle load limit" nhưng thực tế là **"hết hạn chế tốc độ"** (DP.134). Bộ dữ
liệu cũ có class `axle_load_limit` 282 box hoàn toàn sai ngữ nghĩa.

**Bài học augmentation:** `fliplr = 0.0` **bắt buộc** — bộ này có `no_left_turn` và
`no_right_turn` là hai class riêng. Lật ngang sẽ sinh nhãn sai.

**Hạn chế:** TT100K là ảnh **street-view panorama Trung Quốc**, không phải dashcam.
Taxonomy đã hợp Việt Nam nhưng **phân bố ảnh thì chưa**. Model là **pretrain**, chưa
phải bản xuất xưởng.

**Khi triển khai đặt `conf = 0.6`.** Hai video độc lập cho kết quả trùng khít:
detection đúng ở conf 0.67–0.97, false positive ở 0.26–0.50. Ở conf 0.25 model bắt
nhầm **lan can đường** thành `height_limit` và **mái nhà hình tam giác** thành
`w_roadworks`.

#### ✅ Pha tắt mosaic — ĐÃ CHẠY XONG trên máy LOCAL

Đọc lại `args.yaml` của lượt train đầu cho thấy ba vấn đề, đều truy được về số:

| Vấn đề | Bằng chứng |
|---|---|
| **Pha `close_mosaic` CHƯA TỪNG CHẠY** | `epochs=100, close_mosaic=15` → tắt mosaic từ ep **85**, mà early-stop dừng ở ep **28** |
| **Hộp không khít** | mAP50 **0.9436** nhưng mAP50-95 chỉ **0.7117** — chênh 23 điểm |
| **`optimizer: auto`** | đúng bẫy D.1. Lần đó vô hại vì `lr0` vốn đã là 0.01, nhưng fine-tune cần lr thấp nên để `auto` là hỏng hẳn |

Lệnh đã chạy (RTX 3060, `runs/signs_nomosaic`, 12 epoch / 1h35):

```bash
python3.14 train.py --from-weights weights/BEST_signs_vn27_ep21.pt \
  --data ../../data/RoadWatch_Dataset/traffic_signs_vn_1280/dataset.yaml \
  --imgsz 1280 --batch 6 --workers 4 --epochs 12 --patience 5 \
  --mosaic 0.0 --close-mosaic 0 \
  --optimizer MuSGD --lr0 0.001 --lrf 0.01 --cos-lr --name signs_nomosaic
```

`train.py` đã được bổ sung `--from-weights`, `--mosaic`, `--lr0`, `--cos-lr`,
`--optimizer`, và **mặc định `optimizer` đổi từ `auto` sang `MuSGD`**.

> ⚠️ Đo trên máy local trước khi chạy: `batch 6 @1280` dùng ~8 GB / 12 GB. Batch 8
> lên ~11.8 GB — sát trần, không đáng mạo hiểm cho lượt chạy 3 tiếng.
> `workers=4` chạy được (lỗi `ConnectionResetError` của python3.14 chỉ gặp ở
> `model.val()`, không gặp khi train).

**Kết quả (val TT100K, imgsz 1280, cùng script `evaluate.py`):**

| | mAP50 | mAP50-95 | P | R |
|---|---:|---:|---:|---:|
| gốc (ep21) | 0.9436 | 0.7117 | 0.8817 | 0.8803 |
| tắt mosaic (ep8) | **0.9583** | **0.7394** | **0.8883** | **0.9222** |
| Δ | **+1.47** | **+2.77** | +0.66 | **+4.19** |

`best.pt` rơi vào **epoch 8/12**; 4 epoch cuối dao động quanh đó chứ không vượt.
**25/27 class** đều tăng mAP50-95. Chỉ hai class tụt, đều rất nhẹ:
`no_vehicles` −1.44 và `no_bicycle` −0.68.

**Bốn class kém nhất lại là bốn class hưởng lợi nhiều nhất** — đây là phần bất ngờ:

| class | mAP50 cũ → mới | mAP50-95 cũ → mới | Δ 50-95 |
|---|---|---|---:|
| `w_roadworks` | 0.825 → 0.841 | 0.491 → **0.550** | **+5.92** ← nhiều nhất |
| `w_crossroad` | 0.842 → **0.902** | 0.618 → 0.676 | **+5.83** |
| `w_pedestrian` | 0.900 → **0.923** | 0.620 → 0.666 | +4.64 |
| `w_children` | 0.956 → **0.984** | 0.695 → 0.715 | +2.01 |

`w_roadworks` precision **0.573 → 0.690 (+11.7 điểm)** mà **không thêm một ảnh
negative nào**. Việc "thêm negative cho `w_roadworks`" (mục E #14) vì thế đã được
pha tắt mosaic làm hộ một phần lớn — nên hạ ưu tiên, chưa xoá.

**Đọc lại giả thuyết P2/4.** Chẩn đoán cũ là "bốn class tam giác vàng kém vì
pictogram bé bên trong → cần head P2/4". Số mới cho thấy phần lớn khoảng cách đó
là **hộp lỏng**, không phải nhầm pictogram: sửa bằng 12 epoch tắt mosaic đã lấy
lại 2–6 điểm mỗi class. P2/4 vẫn có thể giúp thêm nhưng **không còn là ứng viên số
một**, và cái giá của nó là train lại từ đầu ~10h.

**Thứ CÒN LẠI sau pha này** — vẫn là hộp lỏng, nhưng ở nhóm class khác:

| class | mAP50 | mAP50-95 | chênh |
|---|---:|---:|---:|
| `pedestrian_crossing` | 0.972 | **0.564** | **41 điểm** |
| `no_entry` | 0.984 | 0.686 | 30 điểm |
| `direction_mandatory` | 0.985 | 0.703 | 28 điểm |
| `w_other_danger` | 0.932 | 0.677 | 26 điểm |

`pedestrian_crossing` vẫn là ca cực đoan (chỉ thu hẹp từ 43 xuống 41 điểm). Ba
trong bốn class này là biển **hình chữ nhật / mũi tên lớn** chứ không phải tam
giác vàng — tức nguyên nhân còn lại **không** nằm ở pictogram nhỏ. Cần chẩn đoán
riêng trước khi đổ công vào P2/4.

**Hai class duy nhất còn dưới mAP50 0.90:** `w_roadworks` 0.841 và
`no_bicycle` 0.886.

#### Kiểm chứng trên dashcam thật — `data/test/test_video3.mp4`

Val TT100K là street-view Trung Quốc, nên phải kiểm trên đúng miền dữ liệu đích.
Chạy **cả hai** model lên toàn bộ 5.402 frame ở `conf 0.6`, `imgsz 1280`:

| | cũ (ep21) | mới (nomosaic) |
|---|---:|---:|
| tổng detection | 1.564 | **1.388** |
| frame có detection | 943 | 893 |
| lượt xuất hiện | 92 | **72** |
| — loé ≤3 frame (nghi FP) | 54 | **45** |
| độ liên tục trong lượt dài | 80,7% | **83,9%** |
| lỗ hổng trong lượt dài | 161 | **118** |
| latency GPU trung bình | 11,38 ms | 11,44 ms |

**Model mới bắt ÍT hơn 176 detection — và đó là điều tốt.** Kiểm bằng mắt 5 chỗ
hai model bất đồng (`outputs/compare/`):

| frame | model cũ bắt | thực tế là gì | phán quyết |
|---:|---|---|---|
| 370–373, 609 | `height_limit` 0.61–0.69, 15×17 px | **ăng-ten vây cá trên nóc ô tô phía trước** | ❌ FP, mới đã bỏ |
| 4292 | `no_left_turn` 0.61, 10×12 px | **vật sau lưng người đi xe máy** | ❌ FP, mới đã bỏ |
| 3522 | `pedestrian_crossing` 0.63, 20×49 px | **tán lá trên nền trời** | ❌ FP, mới đã bỏ |
| 3034–3077 | `pedestrian_crossing` 0.61–0.80, 13×21 px | **biển xanh THẬT trên cột** | ✅ biển thật — **mới BỎ SÓT** |
| 4663–4683 | *không thấy gì* | **biển hiệu lệnh xanh mũi tên, rất rõ** | ✅ **mới bắt được 25 frame liên tục** |

Hai FP đầu là **loại nguy hiểm nhất cho ADAS**: "giới hạn chiều cao" từ ăng-ten ô
tô và "cấm rẽ trái" từ lưng người đi xe máy đều là cảnh báo sai gửi thẳng tới tài
xế. Cả hai biến mất mà **không cần thêm một ảnh negative nào**.

Model mới cũng bắt được cụm biển tam giác cam công trường ở f5017–5040 (13 frame)
mà model cũ bỏ qua hoàn toàn — khớp với mức tăng `w_pedestrian` +4,6 và
`w_roadworks` +5,9 trên val. (Nhãn có thể sai — trông giống `w_roadworks` hơn
`w_pedestrian` — nhưng bắt được vật thật vẫn hơn bỏ sót.)

> ⚠️ **Giới hạn của phép kiểm này.** Chỉ soi 5 trong số các chỗ bất đồng, và chỉ
> trên **một** video — đúng thứ bài học D.13 cảnh báo. Kết luận "ít detection hơn
> = tốt hơn" đứng vững cho 4/5 mẫu đã soi, không phải cho toàn bộ 176 detection
> chênh lệch. Còn **một ca bỏ sót thật** (biển xanh f3034–3077) chưa giải thích được.

Sản phẩm: `outputs/test_video3_SOSANH_cu_vs_moi.mp4` (ghép đôi toàn bộ),
`outputs/test_video3_HIGHLIGHT_5_ca.mp4` (19,6 s, 5 ca trên),
`outputs/compare/*.jpg` (ảnh phóng to).

### C.2. `detection_yolo26s` — Xe/Người/Đèn ✅ v1 XONG · ✅ v2 XONG

**v1 đã kết thúc** ở epoch 38/60 (early-stop, `patience=20` tính từ đỉnh ep18).
Toàn bộ kết quả, chẩn đoán và bài học: [`detection_yolo26s/TRAINING_REPORT.md`](detection_yolo26s/TRAINING_REPORT.md).

**Ba phát hiện từ v1:**

1. **Lỗi chủ đạo là BỎ SÓT, không phải nhầm class.** Ma trận nhầm lẫn trên 2.000
   ảnh val: bỏ sót 25–46% tuỳ class. Kể cả `car` (65.205 box train) vẫn **sót
   30%**. Model không nhầm — nó **không nhìn thấy**. Recall tổng 0.596.
2. **Đây là bài toán vật nhỏ, và `imgsz=960` làm nó tệ đi.** Ảnh gốc BDD100k là
   1280×720; train ở 960 là **thu nhỏ 0.75×**. Đèn giao thông cạnh trung bình
   21 px → còn **15.7 px**, chỉ chiếm ~2×2 ô trên feature map P3. 85% đèn đã nhỏ
   hơn 32 px ngay ở ảnh gốc.
3. **Pha `close_mosaic` chưa từng chạy** — `epochs=60, close_mosaic=15` → tắt
   mosaic từ ep45, early-stop dừng ở ep38. **Lặp lại đúng sai lầm của model biển
   báo.** Xem bài học D.12.

**v2 đã chạy xong trên EC2** (`runs/phase2_v2`), chín thay đổi, mỗi cái truy được
về một số đo:

| # | Thay đổi | Bằng chứng |
|---|---|---|
| 1 | `imgsz` 960 → **1280** | phát hiện 2 — 1280 là độ phân giải GỐC của BDD100k |
| 2 | train 7.000 → **16.000 ảnh duy nhất** | phát hiện 1 — recall là nút thắt ở MỌI class |
| 3 | **nhân bản `tl_yellow` ×4** | mở rộng 7k→20k làm `car:tl_yellow` xấu đi 22:1 → **66:1**; nhân bản kéo về **18:1** |
| 4 | `hsv_h` 0.010 → **0.0** | **19.7% đèn vàng thật bị đoán thành `tl_red`**; màu là đặc trưng phân biệt DUY NHẤT của ba class `tl_*` |
| 5 | `hsv_s` 0.50 → 0.40 | cùng lý do |
| 6 | `scale` 0.50 → **0.40** | 85% đèn đã nhỏ hơn 32 px; thu nhỏ thêm là chế tạo vật thể không thể phát hiện rồi phạt model vì nó |
| 7 | `epochs/patience/close_mosaic` 60/20/15 → **30/12/8** | phát hiện 3 — cấu hình cũ khiến pha mosaic-off **bất khả thi** |
| 8 | `cos_lr` **bật** | lịch tuyến tính trên trục 60 epoch bị cắt ở 38, lr còn 0.00039 khi dừng |
| 9 | **bỏ pha 1** | head 7 class KHÔNG còn khởi tạo ngẫu nhiên → lý do tồn tại của pha 1 đã hết. Khởi tạo thẳng từ `best.pt` (mAP50 0.639) thay vì từ COCO |

**Val set giữ NGUYÊN** (trùng 2000/2000, 0 rò rỉ train/val) nên so sánh v1/v2 công
bằng. Bộ lấy mẫu là tất định nên bộ 20.000 là **tập cha thực sự** của bộ 7.000.

#### Kết quả v2 — chín thay đổi, 11,9 giờ T4, +2,3 điểm mAP50

Dừng ở **epoch 24/30** (early-stop, `patience=12`, đỉnh ở **ep12**).
Weights: `detection_yolo26s/weights/BEST_detection_bdd20k_v2_ep12.pt`

| | mAP50 | mAP50-95 | P | R |
|---|---:|---:|---:|---:|
| v1 (ep18, @960) | 0.6402 | 0.3361 | 0.6652 | 0.5960 |
| v2 (ep12, @1280) | **0.6633** | **0.3539** | **0.6802** | **0.6223** |
| Δ | +2.31 | +1.78 | +1.49 | +2.63 |

Mỗi model đo ở **đúng độ phân giải nó được train**, trên **cùng 2.000 ảnh val**
(trùng khít, 0 rò rỉ). **Cả 7 class đều tăng cả hai chỉ số** — không class nào tụt.

Per-class:

| class | mAP50 v1 → v2 | mAP50-95 v1 → v2 | Δ 50-95 | Δ recall |
|---|---|---|---:|---:|
| `car` | 0.786 → **0.825** | 0.494 → **0.527** | **+3.27** | +4.18 |
| `large_vehicle` | 0.706 → **0.744** | 0.501 → **0.534** | **+3.26** | +1.91 |
| `person` | 0.731 → 0.756 | 0.377 → 0.398 | +2.06 | +2.08 |
| `tl_green` | 0.709 → 0.730 | 0.294 → 0.309 | +1.50 | −1.30 |
| `tl_red` | 0.579 → 0.609 | 0.224 → 0.238 | +1.37 | +5.08 |
| `two_wheeler` | 0.587 → 0.592 | 0.296 → 0.305 | +0.86 | −0.23 |
| **`tl_yellow`** | 0.383 → 0.387 | 0.166 → **0.168** | **+0.15** | +6.72 |

> 🚨 **Giả thuyết "vật nhỏ" KHÔNG được xác nhận.** Lý do số một để nâng `imgsz`
> 960 → 1280 là *"đèn giao thông cạnh 21 px bị thu còn 15,7 px"*. Nếu đúng thì ba
> class `tl_*` phải hưởng lợi nhiều nhất. Đo thật thì **ngược lại**: `car` và
> `large_vehicle` — hai class LỚN nhất — tăng nhiều nhất (+3,3), còn `tl_yellow`
> gần như đứng im (+0,15). Cái thực sự tăng là **recall của class có nhiều dữ
> liệu**, tức thứ được giải thích bởi thay đổi #2 (7k → 16k ảnh), không phải #1.

> 🚨 **Đèn vàng đã CẠN NGUỒN — nay đã đo được.** Cả BDD100k chỉ có 3.423 box
> `tl_yellow`, và bộ 20.000 ảnh đã chứa **3.138 — tức 92% toàn bộ tồn tại**. Nhân
> bản ×4 chỉ cân lại tỉ trọng gradient. Kết quả sau 11,9 giờ: mAP50-95 **+0,15
> điểm**, recall +6,7 nhưng precision **−6,8** (0.459 → 0.391) — model chỉ đoán
> liều hơn. **Nhân bản không tạo thông tin mới, và đây là số đo chứng minh điều
> đó.** Muốn `tl_yellow` tốt thật thì phải có dữ liệu đèn vàng MỚI.

> ⚠️ **Pha tắt mosaic của v2 lại KHÔNG chạy được — bẫy D.12 lần thứ BA.**
> `epochs=30, close_mosaic=8` → tắt mosaic từ ep **23**. Nhưng `patience=12` tính
> từ đỉnh ep12 nên early-stop nổ ở ep **24** — pha mosaic-off chỉ sống **2 epoch**
> (23, 24), và cả hai đều *thấp hơn* ep22 (0.6578 / 0.6580 so với 0.6626). Tệ hơn:
> `best.pt` là **ep12**, tức từ TRƯỚC pha đó, nên v2 xuất xưởng **không mang chút
> lợi ích nào của pha tắt mosaic**.
>
> Lượt biển báo vừa xong cho biết chính xác cái giá phải trả: ở epoch 1 pha này
> gần như không nhúc nhích (+0,08 mAP50-95), lợi ích chỉ đến từ epoch 2 trở đi và
> cộng dồn tới **+2,77** sau 12 epoch. Hai epoch là **quá ngắn để kết luận bất cứ
> điều gì** — chưa nói tới việc bị early-stop cắt.
>
> **Việc nên làm tiếp:** fine-tune riêng từ `best.pt` của v2 với `mosaic=0`,
> `lr0=0.001`, `cos_lr`, 12 epoch — đúng công thức đã hiệu quả trên biển báo.
> Ước ~30 phút/epoch trên T4 @1280 → **~6 giờ**.

#### ❌ Pha tắt mosaic cho v2 — ĐÃ THỬ VÀ DỪNG SỚM (kết quả âm)

`tmux det3`, `runs/phase2_v2_nomosaic`. Cùng công thức đã cho biển báo +2,77:

```bash
python3 train.py --phase 2 \
  --from-weights runs/phase2_v2/weights/best.pt \
  --data /opt/dlami/nvme/data/detection_bdd20k/dataset.yaml \
  --imgsz 1280 --batch 8 --workers 8 \
  --epochs2 12 --patience 12 --close-mosaic 0 --mosaic 0.0 \
  --name phase2_v2_nomosaic
```

**Dừng ở epoch 5/12 vì không đạt tiêu chí đặt TRƯỚC khi chạy** ("nếu tới ep5–6 mà
mAP50-95 vẫn dưới 0.3540 thì dừng"). Kết quả từng epoch:

| epoch | mAP50 | mAP50-95 | R | so với v2 gốc |
|---:|---:|---:|---:|---|
| — (v2 ep12) | **0.6633** | **0.3540** | 0.6222 | mốc |
| 1 | 0.6611 | 0.3499 | 0.6289 | −0,41 |
| 2 | 0.6583 | 0.3496 | 0.6165 | −0,44 |
| 3 | 0.6558 | 0.3470 | 0.6102 | −0,70 |
| 4 | 0.6541 | 0.3464 | 0.6150 | −0,76 |
| 5 | 0.6530 | 0.3464 | 0.6158 | −0,76 |

**Không epoch nào vượt mốc, và mAP50 giảm đơn điệu cả 5 epoch.** Khác hoàn toàn
biển báo, nơi ep1 đã ngang mốc và ep2 đã vượt. Warmup 3 epoch đã hết từ ep3 nên
ep4–5 là số đọc sạch, không đổ cho lr được.

**Vì sao công thức chuyển miền thất bại — cùng triệu chứng, khác nguyên nhân.**
Cơ sở để chạy là khoảng chênh mAP50/mAP50-95: biển báo 23 điểm, detection **31
điểm**, trông còn "đáng sửa" hơn. Nhưng chênh lệch đó có ít nhất hai nguyên nhân:

| | biển báo | detection |
|---|---|---|
| vật thể | biển cứng, cạnh rõ, cỡ 20–80 px | **85% đèn nhỏ hơn 32 px** |
| vì sao hộp lỏng | mosaic thu nhỏ/méo → hồi quy hộp kém | **độ phân giải chặn trên**: hộp 15 px không thể khít |
| tắt mosaic làm gì | siết hộp, +2,77 | **bỏ mất regularization** trên model đã hội tụ → recall tụt |

Đây là **ca thứ ba của D.18**: một khoảng chênh mAP50/mAP50-95 lớn là *triệu
chứng*, không phải *chẩn đoán*. Lần này tôi mắc lỗi đó dù đã tự viết bài học ấy
hôm trước — nên D.12 cần sửa lại: câu *"dấu hiệu cần pha này: mAP50 cao mà
mAP50-95 thấp"* chỉ đúng khi vật thể **đủ lớn để hộp có thể khít hơn**.

**Giá phải trả:** ~2,5 giờ T4. **Giá tránh được nhờ đặt tiêu chí trước:** 7 epoch
còn lại, ~3,5 giờ. Tiêu chí dừng viết ra trước khi nhìn số là thứ đã cứu lượt này.

Bản dùng chính vẫn là `BEST_detection_bdd20k_v2_ep12.pt`. Số liệu lượt bỏ dở giữ
ở `runs_ec2/phase2_v2_nomosaic_ABORT/`.

**v1 (giữ lại để đối chứng):** dừng ở epoch 38/60 (early-stop, `patience=20`).

| | mAP50 | mAP50-95 |
|---|---:|---:|
| Đỉnh mAP50 | ep 23 = **0.6403** | 0.3352 |
| Đỉnh mAP50-95 | ep 18 | **0.3358** ← `best.pt` |

Weights đã tải về: `detection_yolo26s/weights/BEST_detection_bdd7_ep18.pt`

**7 class:** `person, two_wheeler, car, large_vehicle, tl_red, tl_yellow, tl_green`

Per-class v1 (val, imgsz 960):

| Class | mAP50 | mAP50-95 |
|---|---:|---:|
| car | 0.786 | 0.494 |
| person | 0.731 | 0.377 |
| tl_green | 0.709 | 0.294 |
| large_vehicle | 0.706 | **0.501** |
| two_wheeler | 0.587 | 0.296 |
| tl_red | 0.579 | 0.224 |
| **tl_yellow** | **0.383** | 0.166 |

**Dữ liệu:** `data/RoadWatch_Dataset/detection_bdd7/` (7,000 train / 2,000 val,
154,107 box). Script: `tools/dataset_processor/prepare_bdd100k_det.py`

**Vì sao gộp class như vậy** (đếm thật trên 70,000 ảnh BDD100k, 1.94M box):

- `truck + bus + train → large_vehicle`: cùng hồ sơ động học, đưa mất cân bằng
  61:1 xuống 17:1. **Đã được chứng minh đúng** — `large_vehicle` chỉ 8,651 box mà
  mAP50-95 **0.501, cao nhất bảng**, vượt cả `car` (65,205 box, 0.494).
- **KHÔNG gộp `car` vào**: mất thông tin bề ngang thật (1.8m vs 2.5m) cần cho ước
  lượng khoảng cách, và mất khả năng phân biệt trong cảnh báo Tầng 4.
- `rider → person`: rider *là* người, box xe hai bánh đã bắt phần phương tiện.
  Tránh hai box cùng class chồng nhau làm rối ByteTrack.
- **BỎ HẲN `traffic_sign`**: `sign_traffic_yolo26s` đã làm việc đó. Chiếm 17.9%
  tín hiệu train cho việc thừa. **Lợi ngoài dự kiến:** biển vẫn trong ảnh nhưng
  không nhãn → học như background → giảm nhầm biển thành đèn.
- **BỎ HẲN `traffic light [none]`** (57,225 box, 30.7% số đèn): nhìn giống hệt ba
  màu kia, là nghi phạm chính gây collapse ở HydraNet Head 2.

**Lấy mẫu 10% theo chất lượng, không ngẫu nhiên.** `car` có mặt ở 98.9% ảnh nên
chọn theo class hiếm thì class phổ biến tự đủ. Kết quả: giữ **85.9% số box
`tl_yellow`** và **70.5% `two_wheeler`** trong khi chỉ lấy 10% ảnh. Mất cân bằng
`car:tl_yellow` giảm từ **209:1 xuống 22:1**.

**🚨 Khoảng trống lớn nhất của toàn dự án:** BDD100k có `motor` chỉ **3,002 box**
(tỉ lệ 238:1 so với `car`) và `two_wheeler` **70% là xe đạp Mỹ**, không phải xe máy
Việt Nam. Ảnh kiểm chứng: `data/visualization/bdd8_two_wheeler.jpg`. Xe máy là
phương tiện chủ đạo ở Việt Nam — **bắt buộc bổ sung dữ liệu Việt Nam**.

### C.3. `sem_yolo26s` — Drivable + Vạch kẻ ✅ XONG (dừng chủ động)

**Kết quả:** mIoU **0.6412**, pixel accuracy 0.9383 (epoch 13/25 pha 2, dừng chủ động).

Weights: `sem_yolo26s/weights/BEST_sem_bdd4_ep13.pt`

| Class | IoU |
|---|---:|
| background | 0.9567 |
| drivable_direct | **0.7312** |
| drivable_alternative | 0.5900 |
| **lane_marking** | **0.2868** |

**Vì sao KHÔNG giữ nguyên class `road` của Cityscapes:** đo thực tế cho thấy
Cityscapes `road` phủ **32.7%** pixel còn BDD `drivable` chỉ **21.0%**. Cityscapes
trả lời *"pixel này có phải mặt đường không"*; BDD trả lời *"xe tôi có được đi vào
đây không"* — chỉ phủ làn của mình và làn chuyển sang được. **Tầng 2 (Cut-in
Detection) cần định nghĩa thứ hai.** Ảnh so sánh: `data/visualization/sem_vs_bdd.jpg`

**`lane_marking` IoU 0.2868 KHÔNG có nghĩa là hỏng.** Đo sâu trên 150 ảnh:
recall **0.5341**, độ dày dự đoán **1.35×** nhãn thật, và **precision nhảy từ 0.40
lên 0.64 khi cho phép lệch 2 pixel**. Model **tìm đúng chỗ nhưng vẽ dày và lệch vài
pixel**. IoU rất khắc nghiệt với cấu trúc mảnh. Nguyên nhân: train ở `imgsz=640`
trong khi ảnh gốc 1280×720 — vạch rộng 3 px còn ~1.5 px.

**Chuyển miền sang Việt Nam RẤT TỐT** — khác hẳn model biển báo. Chạy trên
`test_video3.mp4`: làn ego bám đúng và ổn định, latency 5.30 ms. Lý do: hình học mặt
đường và phối cảnh camera giống nhau ở mọi quốc gia; biển báo thì phụ thuộc quy
chuẩn từng nước. Ảnh: `data/visualization/sem_video3.jpg`

**Dữ liệu:** `data/RoadWatch_Dataset/sem_bdd4/` (5,998 train / 1,500 val).
Script: `tools/dataset_processor/prepare_bdd100k_sem.py`

> ⚠️ **BẪY DỮ LIỆU:** dùng `data/raw/bdd100k_drivable_maps/labels/`, **KHÔNG** dùng
> `data/RoadWatch_Dataset/masks_drivable/`. Bản đã trích bị **cộng lệch 1**
> (gốc 0→1, 1→2, 2→0) nên giá trị 1 lại là **nền** chứ không phải làn đang đi.
> Tên file gốc có hậu tố `_drivable_id`.

### C.4. `yolo26s-depth` — Chiều sâu ✅ KHÔNG CẦN TRAIN

Zero-shot dùng được: 6.58 ms @640, chiều sâu làn ego 5.44 m (hợp lý).

**Nhưng KHÔNG dùng làm nguồn chính cho TTC.** `calibrate()` chỉ khớp log-affine
**toàn cục**, không phải độ chính xác mét từng pixel. Nguồn chính là **ước lượng
hình học** `Z ≈ f_y·H_cam/(y_đáy − y_chân_trời)` — chi phí ~0 ms, cách ADAS thương
mại làm.

**Depth Anything V2 phải ra khỏi đường chạy real-time** (~50–100 ms/frame trên Orin,
một mình đã vượt ngân sách).

---

### C.5. Tầng 1 hợp nhất — `layer1_pipeline` / `layer1_pipeline_v2` ✅ CHẠY ĐƯỢC

Bốn model chạy **tuần tự** thành một Tầng 1 như `docs/ARCHITECTURE.md`. Vào 1
video, ra `Layer1_PerceptionOutput` (JSONL, đúng `edge_agent/src/contracts.py`) +
video vẽ đầy đủ. Hai bản khác nhau **đúng một biến**: nguồn mặt nạ phân vùng.

| | v1 | v2 |
|---|---|---|
| Nhánh phân vùng | `sem_yolo26s` (6.49M) | **YOLOPv2** (38.96M), bỏ nhánh detection |
| Độ phủ làn (TB 3 đoạn) | **69.9%** | 38.9% |
| Dải lấy từ vạch kẻ 2 bên | 54% | 46% |
| Chi phí nhánh seg | 3.9 ms | 9.7–14.7 ms |

**v1 THẮNG trên footage này.** Vạch kẻ của YOLOPv2 nhìn bằng mắt đẹp hơn hẳn (nét
mảnh, thẳng, hội tụ đúng điểm tụ) nhưng nó thua vì hai lý do: chi phí ép hạ tần số
xuống 10 Hz, và **mất `drivable_alternative`** (YOLOPv2 chỉ có MỘT class drivable,
không tách "làn của tôi" với "làn chuyển sang được" — mà Cut-in Detection cần đúng
phân biệt đó).

**Bỏ nhánh detection của YOLOPv2 — bỏ được đến đâu:** `yolopv2.pt` là TorchScript
đã **trace**, forward là một đồ thị trả `(detection, drivable, lane)`. **Không cắt
được** các lớp tích chập ra khỏi đồ thị; cái bỏ được là **hậu xử lý** (decode +
NMS), tiết kiệm **1.77 ms/khung (12.7%)**.

#### Trích xuất làn — bốn quyết định, mỗi cái từ một phép đo

Đây là phần khó nhất, và tôi đã đi sai ba lần trước khi đúng:

| bản | độ phủ | bề rộng làn | vấn đề |
|---|---:|---:|---|
| v0 mép drivable dài nhất | 30.7% | — | phình thành mép đường — **độ phủ giả** |
| v1 neo `w/2` + tiên nghiệm | 35.0% | 4.08 m | tâm làn KHÔNG ở `w/2` (lệch ~108 px) |
| v2 chỉ vạch kẻ | 7.0% | 3.50 m | `lane_marking` recall 0.53, quá chặt |
| v3 seed cả bề rộng | 19.3% | 5.36 m | **vòng tự củng cố** |
| **v4 hiện tại** | **47.3%** | **4.27 m** | p05–p95 siết còn 3.28–4.98 m |

1. **Neo vào trục camera**, không lấy vệt `drivable_direct` dài nhất. Trên đường
   rộng vệt dài nhất là **cả mặt đường**, không phải làn.
2. **Tách "tâm làn" khỏi "bề rộng làn".** Tâm làn liên tục giữa các khung → seed
   từ khung trước. Bề rộng thì **KHÔNG** được seed: nó tạo vòng tự củng cố (rộng
   quá → mở cửa sổ → bắt phải làn bên → càng rộng). Đo được bề rộng trung vị trôi
   từ 4.1 m lên **7.5 m**.
3. **Cổng hợp lý bằng MÉT, không bằng % khung hình.** Theo phối cảnh mặt phẳng,
   `w_px(y) ≈ (W_làn/H_cam)·(y − y_chân_trời)` — tiêu cự triệt tiêu. Đảo công thức
   ra bề rộng thật rồi loại nếu ngoài 2.2–5.5 m. Cổng cũ *"không rộng quá 80% khung
   hình"* **sai về vật lý**: ở đáy ảnh làn thật sự chiếm gần hết bề ngang.
4. **Lọc vạch kẻ nằm ngang.** Vạch thật nhìn phối cảnh gần thẳng đứng nên hàng quét
   cắt qua chỉ cho vệt ngắn. `sem_yolo26s` hay gán `lane_marking` cho rìa xa của
   vùng chạy được, tạo dải ngang vắt hết ảnh.

Thêm **giữ tạm tối đa 12 lần cập nhật**: xe không đổi làn trong 0.4 giây. Hết hạn
thì trả rỗng — ở ngã tư thì **không có làn** mới là câu trả lời đúng.

---

### C.6. Tầng 2 — ByteTrack thuần numpy ✅ XONG

**Bệnh:** hộp ở xa nhấp nháy. Đo trên 300 khung:

| nhóm | tỉ lệ biến mất ở khung kế |
|---|---:|
| gần (>90px) | 5.5% |
| trung (40–90px) | 26.7% |
| **xa (<40px)** | **31.6%** |

**KHÔNG phải model kém, và train lại KHÔNG chữa được.** Model thật sự thấy vật ở
conf 0.26 khung này rồi 0.24 khung sau; lỗi là ta bắt nó **quyết định cứng trên
từng khung độc lập**. Đặt ngưỡng ở đâu cũng có vật nằm sát ngưỡng.

**Thuốc:** `layer1_pipeline/tracking.py` — ByteTrack hai tầng, thuần numpy (230
dòng). Tự viết vì `lap` và `scipy` đều không có trong python3.14 và `pip` bị PEP
668 chặn; cũng hợp kiến trúc vì Tầng 2 sẽ là C++.

| nhóm | số track | tuổi thọ TB | **≤3 khung** | **có lỗ hổng** |
|---|---:|---:|---:|---:|
| gần | 11 | 110.5 khung | **0%** | 0 |
| trung | 22 | 65.7 | **0%** | 0 |
| xa | 29 | 71.1 | **0%** | 0 |

Chi phí **0.398 ms/khung** CPU — chỉ 27% của 3.0 ms mà ngân sách dành cho cả Tầng
2+3. Xem thêm [`all_report/temporal_stability.md`](all_report/temporal_stability.md) mục 6.

---

### C.7. OCR đọc số trên biển báo ✅ XONG

Model biển báo chỉ trả LOẠI biển, không trả giá trị. Đã nối **PP-OCRv3**
(RapidOCR/onnxruntime, **13.1 MB**: det 2.3 + rec 10.2 + cls 0.6) để cảnh báo Tầng
4 nói được *"giới hạn 60"* thay vì *"có biển giới hạn tốc độ"*.

Cài được dù `pip` bị PEP 668 chặn: onnxruntime **có wheel `cp314`**, và dry-run xác
nhận mọi phụ thuộc là additive — không đụng torch 2.13/ultralytics 8.4.

```bash
pip install --user --break-system-packages rapidocr-onnxruntime
```

**Độ chính xác theo bề rộng biển** (60 mẫu/nhóm, TT100K):

| bề rộng | đọc đúng | đọc ra | **đúng/đọc ra** |
|---|---:|---:|---:|
| <24 px | 53.3% | 53.3% | 100.0% |
| 24–32 px | 80.0% | 85.0% | 94.1% |
| 45–70 px | 98.3% | 98.3% | 100.0% |

**Tính chất quý: khi đọc ra được thì gần như luôn đúng.** Nó chỉ bỏ sót, không đọc
sai — với hệ thống an toàn, bỏ sót an toàn hơn nhiều so với đọc "100" thành "10".

Ba thứ đo được, hai trong đó **ngược trực giác**:

1. **Cắt vành viền để "chỉ còn chữ số" làm sập độ chính xác từ 90% xuống 11.7%.**
   Tầng `det` của PP-OCR **cần vành tròn làm ngữ cảnh** để khoanh vùng chữ.
2. **Có tracker rồi thì phải đọc NHIỀU hơn, không phải ít hơn.** Tỉ lệ đọc thành
   công mỗi khung trên biển 25–30 px chỉ ~25%, nên chính sách đúng là đọc đến khi
   có phiếu đủ mạnh rồi dừng.
3. **Phải có chốt chặn giá trị.** OCR từng đọc biển `90` nghiêng thành `06`; tập
   hợp lệ QCVN (bội số của 5, 5–120) chặn được.

Kết quả trên `test_video3.mp4` (5.402 khung): 26 lần gọi OCR, 140 ms/lần, đọc ra
**`60`**. Cụm biển thứ hai (khung 5097–5174) **không đọc được** dù mắt người đọc
được — đã thử phóng 320/640, CLAHE, xám+chuẩn hoá, unsharp, ×4, ×6, không cách nào.
Chúng quá tối và tương phản thấp. Hệ thống trả "không đọc được" thay vì đoán bừa.

---

### C.8. Docker — đóng gói `layer1_pipeline_v2` ✅ XONG (chưa build thử)

```bash
cd training/layer1_pipeline_v2
docker compose build
docker compose run --rm pipeline --source /data/test_video3.mp4 --name test_video3
```

Base là **`pytorch/pytorch:2.6.0-cuda12.4-cudnn9-runtime`**, không phải
`nvidia/cuda`: torch+CUDA+cuDNN trong ảnh chính thức đã khớp sẵn. Tự cài torch lên
`nvidia/cuda` là chỗ hỏng thường gặp nhất — dễ kéo nhầm bản **CPU-only** rồi mất
GPU mà **không báo lỗi gì**. `requirements.txt` cố tình **không có torch**.

Bộ ghim `torch 2.6.0+cu124 / ultralytics 8.4.130` là **bộ đã chạy được trên EC2 T4
của chính dự án**, không phải bộ mới nhất.

**Đã kiểm gián tiếp** (máy này không chạy được Docker: user không thuộc nhóm
`docker`, không có sudo không mật khẩu) bằng cách dựng đúng cây thư mục mà image sẽ
có rồi chạy từ đó: chạy được khi không có repo xung quanh ✅, trọng số phân giải từ
`weights/` cục bộ 4/4 ✅, OCR đọc ra `60` ✅, payload hợp lệ với
`Layer1_PerceptionOutput` **2000/2000 khung, 0 lỗi** ✅.

**Chưa kiểm:** `docker build` thật và khối GPU trong compose.

> ⚠️ Trọng số 297 MB bị `.gitignore` chặn nên **không đi theo git**. Gửi mã nguồn
> thì phải gửi kèm `weights/` riêng; hoặc gửi ảnh đã build (`docker save | gzip`,
> ~8–9 GB) để người nhận không cần cài gì.

---

## PHẦN D — Bài học kỹ thuật

### D.1. `optimizer=auto` ghi đè `lr0` — bẫy nguy hiểm nhất đã gặp

`ultralytics/engine/trainer.py:1113`:

```python
name, lr, momentum = ("MuSGD", 0.01, 0.9) if iterations > 10000 else ("AdamW", lr_fit, 0.9)
```

Thiết kế hai pha (pha 1 lr 0.01 → pha 2 lr 0.001) bị **vô hiệu hoàn toàn**:

| | Iteration | Auto chọn | Ý định |
|---|---:|---|---|
| Pha 1 | 2,187 | AdamW lr 0.000909 | 0.01 |
| Pha 2 | 26,250 | MuSGD lr **0.01** | **0.001** |

Pha 2 sẽ chạy LR **gấp 10 lần** trên backbone vừa mở — đúng kịch bản phá feature COCO.

**→ Luôn đặt `optimizer="MuSGD"` tường minh.** Bắt được lỗi này nhờ chạy smoke test
local trước khi đẩy lên AWS.

### D.2. Lịch hai pha — cách đúng để tránh quên thảm hoạ

| Pha | `freeze` | `lr0` | Mục đích |
|---|---|---:|---|
| 1 | `10` (backbone) | 0.01 | Head mới học trên feature ổn định |
| 2 | **không** | **0.001** | Toàn mạng tinh chỉnh |

**Khác hoàn toàn HydraNet:** ở đó đóng băng **vĩnh viễn**; ở đây **tạm thời rồi mở**.

Kiểm chứng đã đạt trên cả hai model: mAP50/mIoU **không sụp** khi mở backbone
(detection 0.5912 → 0.6196; semantic 0.5937 → 0.6109).

**Cách xác nhận freeze thật sự hoạt động:** log phải có `Freezing layer 'model.0...'`
đến `'model.9...'`, và **không được có** dòng `setting 'requires_grad=True' for
frozen layer`.

### D.3. Nhãn khuyết quyết định việc tách model, không phải tốc độ

Đo thật: gộp 1 model @960 30 Hz = **15.8 ms/frame**; tách detect@640 30Hz +
biển@960 6Hz = **15.8 ms/frame**. **Bằng nhau.**

Lý do thật để tách: **BDD100k không gán nhãn biển báo, TT100K không gán nhãn xe**.
Train hợp nhất sẽ dạy model bỏ sót có hệ thống.

Ngược lại **đèn giao thông NÊN gộp** vào detector — BDD100k gán nhãn cả hai trên
cùng ảnh.

### D.4. Thang độ phân giải KHÔNG bậc hai

Đo thật `yolo26s` trên RTX 3060: 640 → 6.11 ms, 960 → 7.69 ms (**1.26×**, không
phải 2.25×), 1280 → 12.07 ms (**1.98×**, không phải 4×). Ở 640 model còn bị giới
hạn bởi overhead khởi chạy kernel.

### D.5. Hạ ảnh offline chuyển nút thắt từ CPU sang GPU

TT100K 2048×2048 → 1280: 10.69 GB → 3.42 GB. **GPU utilization từ 12–18% lên 100%.**

Nhãn YOLO đã chuẩn hoá nên **đổi kích thước ảnh KHÔNG cần sửa toạ độ**. Dùng
`INTER_AREA` (phép nội suy đúng cho thu nhỏ).

BDD100k đã là 1280×720 nên **không cần** bước này.

### D.6. Class hiếm không tự động hỏng

Model biển báo: `no_vehicles` chỉ **58 ảnh train** mà đạt mAP50 **0.992** — vì nó
là vòng tròn đỏ rỗng, **hình dáng độc nhất**.

Nhưng `tl_yellow` (2,951 box) chỉ đạt 0.383 — vì đèn vàng **không khác về hình
dáng** với đỏ/xanh, chỉ khác màu ở vài pixel.

**Quy luật: mất cân bằng không giết class hiếm nếu class đó KHÁC BIỆT VỀ THỊ GIÁC.**

### D.7. `best.pt` chọn theo mAP50-95, không phải mAP50

Đã đặt tên file sai một lần vì nhầm điều này. Luôn đọc `ck['epoch']` từ checkpoint
trước khi đặt tên.

### D.8. Augmentation phải hợp ngữ nghĩa từng model

| Model | `fliplr` | Lý do |
|---|---|---|
| `sign_traffic_yolo26s` | **0.0** | Có `no_left_turn`/`no_right_turn` riêng — lật là sinh nhãn sai |
| `detection_yolo26s` | **0.5** | Xe/người/đèn đối xứng ngang |
| `sem_yolo26s` | **0.5** | "Làn đang đi" không phụ thuộc bên |

`sem_yolo26s` còn đặt **`mosaic = 0.0`**: ghép 4 ảnh phá vỡ hình học camera, mà
`drivable_direct` ("làn CỦA TÔI") chỉ có nghĩa trong phối cảnh một camera duy nhất.

### D.9. Đọc bảng per-class, đừng tin mAP tổng

Ở mọi model, class đông đảo kéo chỉ số tổng lên. `evaluate.py` của cả ba model đều
in bảng per-class xếp từ tệ nhất lên và cảnh báo class dưới ngưỡng.

### D.10. Nhìn ảnh, đừng chỉ nhìn số

Nhiều lỗi chỉ lộ ra khi vẽ nhãn lên ảnh:
- `masks_drivable` lệch giá trị (xanh lá phủ cả bầu trời)
- `two_wheeler` chủ yếu là xe đạp Mỹ
- `lane_marking` "tìm đúng nhưng vẽ dày"
- TT100K là ảnh panorama, không phải dashcam

Công cụ: `tools/dataset_processor/visualize_dataset.py`, hàm
`visualize_yolo_dataset()` và `visualize_bdd_masks()`.

### D.11. RAM là nút thắt của máy local, không phải GPU

`sem_yolo26s` với `workers=8` bị **OOM killer giết** ở iteration 13 (GPU mới dùng
1.3/12 GB). Máy chỉ có 14 GB RAM; mỗi worker giữ ảnh **cộng mask** cùng kích thước.

Dấu hiệu sớm: tốc độ tụt từ 1.9 it/s xuống 1.7 s/it — đó là swapping, không phải
model chậm. **`workers=4` là trần an toàn cho semantic trên máy này.**

---

### D.12. `close_mosaic` và `patience` không biết đến nhau — bẫy đã lặp BA lần

`close_mosaic` đếm **ngược từ `epochs` cấu hình**; early-stop cắt theo `patience`.
Hai cơ chế này độc lập. Nếu train dừng trước mốc `epochs − close_mosaic` thì pha
tắt mosaic là **bất khả thi** — không phải "bỏ lỡ", mà là không thể xảy ra.

| model | cấu hình | tắt mosaic từ ep | dừng thật ở ep | `best.pt` ở ep | pha mosaic-off |
|---|---|---:|---:|---:|---|
| `sign_traffic_yolo26s` | 100 / cm 15 / pat 25 | 85 | 28 | 21 | ❌ chưa từng chạy |
| `detection_yolo26s` v1 | 60 / cm 15 / pat 20 | 45 | 38 | 18 | ❌ chưa từng chạy |
| `detection_yolo26s` v2 | 30 / cm 8 / pat 12 | 23 | 24 | **12** | ⚠️ chạy 2 ep rồi bị cắt, và `best.pt` nằm TRƯỚC nó |

**Sửa `close_mosaic < patience` là CHƯA ĐỦ.** v2 đã làm đúng điều đó (8 < 12) mà
vẫn hỏng, vì `patience` đếm từ **đỉnh**, không phải từ epoch cuối. Đỉnh rơi vào
ep12 → early-stop nổ ở ep24, chỉ một epoch sau khi mosaic tắt.

**Điều kiện đúng:** `epochs − close_mosaic` phải nhỏ hơn `epoch_đỉnh + patience`,
và pha mosaic-off cần **ít nhất ~8–12 epoch** để trả công. Vì `epoch_đỉnh` không
biết trước, cách chắc ăn là **tách hẳn pha tắt mosaic thành một lượt fine-tune
riêng** từ `best.pt` — cách này đã đo được trên biển báo:

| | mAP50 | mAP50-95 |
|---|---:|---:|
| trước | 0.9436 | 0.7117 |
| sau 12 ep tắt mosaic | **0.9583** | **0.7394** |

Đường đi của mAP50-95 (val trong vòng train) giải thích vì sao 2 epoch là vô
nghĩa: ep1 **+0,08** (gần như đứng im), ep2 +0,83, ep6 +2,49, ep8 **+3,03**
(đỉnh, `best.pt`). **Lợi ích của pha này đến chậm một epoch rồi mới cộng dồn.**

> ℹ️ Hai con số cho cùng `best.pt`: **0.7420** (val trong vòng train) và **0.7394**
> (`evaluate.py` chạy riêng). Chênh 0,26 điểm là do khác `batch`/`rect` giữa hai
> đường đo. Bảng trên dùng `evaluate.py` cho **cả hai** cột nên so sánh vẫn công
> bằng; đừng trộn hai nguồn số.

Dấu hiệu cần pha này: **mAP50 cao mà mAP50-95 thấp** — tìm đúng chỗ nhưng hộp
lỏng.

> ⚠️ **Dấu hiệu trên CHƯA ĐỦ.** Nó chỉ đúng khi vật thể **đủ lớn để hộp có thể
> khít hơn**. Áp đúng công thức này lên `detection_yolo26s` v2 (chênh 31 điểm,
> còn lớn hơn biển báo) thì kết quả **âm**: −0,76 mAP50-95 sau 5 epoch, giảm đơn
> điệu, phải dừng sớm. Ở đó 85% đèn giao thông nhỏ hơn 32 px nên mAP50-95 bị trần
> độ phân giải chặn, không phải mosaic. Xem C.2 và D.18.

### D.13. Đo trên MỘT cửa sổ video là không đủ để kết luận

Tôi dò tham số trích xuất làn suốt trên đoạn `f1200` và thấy v2 (38.8%) ngang v1
(36.8%). Đo thêm hai đoạn thì v1 nhảy lên **96.8%** và **76.0%** — hoá ra f1200 là
đoạn **tệ nhất** của v1 (đường rộng, vạch mờ).

**Phương sai giữa các đoạn lớn hơn phương sai giữa hai model.** Mọi so sánh về độ
phủ làn phải đo trên ít nhất 3 đoạn khác loại đường.

### D.14. Thước đo phải khớp với thứ đang đo

Tỉ lệ nhấp nháy kiểu *"detection ở khung N có tìm được hộp cùng class IoU > 0.5 ở
khung N+1 không"* — kể cả con số 6.7% trong báo cáo cũ — **không dùng được để đánh
giá tracker, và thiên vị nặng với vật nhỏ**: hộp 20 px dịch 8 px đã tụt IoU xuống
~0.4 dù bám hoàn hảo.

Đo lại bằng thước đo đó sau khi bật ByteTrack vẫn ra 31.3% cho vật xa, trong khi
thực tế **0% track sống ≤3 khung và 0 track có lỗ hổng**. Suýt kết luận tracker vô
dụng. Có tracker rồi thì thước đo đúng là **tuổi thọ và tính liên tục của track**.

### D.15. Đừng "tối ưu" tiền xử lý bằng cảm tính

Hai lần trong cùng một phiên, "cải tiến" hợp lý về trực giác làm sập kết quả:

| việc | trực giác | thực tế |
|---|---|---|
| Cắt vành viền biển báo trước khi OCR để "chỉ còn chữ số" | bớt nhiễu | **90% → 11.7%** — tầng det cần vành làm ngữ cảnh |
| Cắt lõi mặt nạ để tìm biên làn | bớt mép đường | mất nhiều dải hơn, phải quay lại |

Cả hai chỉ lộ ra khi **đo có đối chứng**. Mỗi thay đổi tiền xử lý phải có một con
số đi kèm, không thì đừng đổi.

### D.16. Phủ màu mặt nạ làm TỐI cả ảnh — lỗi im lặng

`cv2.addWeighted(frame, 1-alpha, overlay, alpha, 0)` với `overlay` là ảnh đen ở
mọi chỗ không có mặt nạ sẽ nhân **toàn ảnh** với `(1-alpha)`. Đo trên khung thật:
trời **−36.7%**, cây **−37.4%**, khớp y hệt mức −35% mà `alpha = 0.35` sinh ra.

Video demo tối hơn hẳn video gốc và người xem dễ tưởng camera phơi sáng kém. Sửa:
chỉ ghi đè **trong** vùng mặt nạ (`out[region] = blended[region]`).

> Lỗi gốc nằm ở `sem_yolo26s/predict.py:90-93` — nơi hàm này được chép ra. **File
> đó vẫn còn lỗi**, mọi video nó sinh ra đều tối đi 35%.

### D.17. Cẩn thận `pkill -f` và file trùng tên module chuẩn

Hai lần mất thời gian vì hai lỗi môi trường không liên quan tới ML:

* `pkill -f "probe_w"` giết luôn **các job chờ của chính mình** vì chuỗi đó nằm
  trong dòng lệnh của chúng. Tương tự cảnh báo cũ về `pkill -f 'train.py'` qua SSH.
* Để file tên `inspect.py` cạnh script khiến `import torch` **chết**: thư mục
  script nằm đầu `sys.path` nên nó che module chuẩn `inspect`. Đừng đặt file trùng
  tên module chuẩn (`inspect.py`, `types.py`, `json.py`…) cạnh script.

### D.18. Chẩn đoán đúng triệu chứng ≠ chẩn đoán đúng nguyên nhân

Hai lần trong cùng một ngày, một giả thuyết nghe rất hợp lý đã **không sống sót
qua phép đo** — dù cả hai lần kết quả cuối vẫn tốt lên. Cái tốt lên đến từ **lý do
khác** với lý do tôi viết trong kế hoạch:

| giả thuyết | dự đoán | đo thật |
|---|---|---|
| `imgsz` 960→1280 để cứu **vật nhỏ** (đèn) | ba class `tl_*` hưởng lợi nhiều nhất | `car` + `large_vehicle` (**lớn nhất**) tăng nhiều nhất +3,3; `tl_yellow` +0,15 |
| 4 class tam giác vàng kém vì **pictogram bé** → cần P2/4 | tắt mosaic không giúp nhóm này | chính 4 class đó tăng **nhiều nhất** (+2,0 … +5,9) khi chỉ tắt mosaic |
| detection chênh 31 điểm mAP50/50-95 → tắt mosaic sẽ siết hộp như biển báo | +2 … +3 mAP50-95 | **−0,76 sau 5 epoch, giảm đơn điệu** → dừng sớm |

**Vì sao điều này quan trọng:** cả hai giả thuyết đều dẫn tới một việc **đắt** —
head P2/4 (train lại ~10h) và `imgsz` 1280 (gấp ~1,8× thời gian mỗi epoch). Nếu
không đo per-class mà chỉ nhìn mAP tổng đi lên, tôi đã ghi nhận sai công trạng và
tiếp tục đầu tư theo hướng sai.

**Quy tắc:** khi một thay đổi được biện minh bằng một cơ chế cụ thể ("giúp vật
nhỏ", "giúp pictogram bé"), hãy kiểm tra **đúng cái nhóm class mà cơ chế đó nhắm
tới**. mAP tổng tăng KHÔNG phải bằng chứng cho cơ chế.

**Ca thứ ba nặng hơn hai ca đầu**, vì lần đó kết quả vẫn tốt lên (chỉ ghi sai công
trạng), còn lần này nó **thật sự xấu đi**. Và tôi mắc đúng lỗi này ngay hôm sau
khi tự viết ra bài học. Khoảng chênh mAP50/mAP50-95 là **triệu chứng**; nguyên
nhân có thể là hộp lỏng sửa được (biển báo) *hoặc* trần độ phân giải không sửa
được (85% đèn < 32 px). Cùng triệu chứng, ngược chỉ định.

**Thứ đã cứu lượt này không phải là chẩn đoán đúng, mà là tiêu chí dừng viết
trước khi nhìn số.** "Tới ep5–6 mà chưa vượt 0.3540 thì dừng" — nêu ra lúc còn
đang tin vào giả thuyết, nên khi số về xấu thì không có chỗ để dời cột mốc. Mọi
lượt train tốn tiền nên có một câu như vậy trước khi bấm chạy.

### D.19. Chốt trạng thái ngay khi lượt train kết thúc

v2 kết thúc lúc 19:30 UTC nhưng phiên làm việc đã ngắt trước đó, nên GPU T4 nằm
không tới khi có người vào xem. `tmux` cũng đã tắt theo. Kết quả vẫn an toàn nhờ
`nohup` ghi log ra file và script tự `cp` sang `/home/ubuntu/backup_v2` — nhưng
đó là may, không phải thiết kế.

**Nên có:** bước cuối của script train tự chạy `evaluate.py` và ghi JSON per-class,
để lượt chạy tự khép kín thay vì chờ người.


## PHẦN E — Việc còn lại

| # | Việc | Ghi chú |
|---|---|---|
| 1 | ~~Đấu nối ByteTrack (Tầng 2)~~ | ✅ **XONG** — xem C.6. Tự viết thuần numpy, 0% track sống ≤3 khung |
| 2 | 🚨 **Bổ sung dữ liệu xe máy Việt Nam** | Khoảng trống lớn nhất — BDD100k chỉ có 3,002 box `motor` |
| 3 | Fine-tune biển báo trên dashcam Việt Nam | Zalo AI 2020 / VTSDB100 / tự gán nhãn |
| 4 | Train lại `sem_yolo26s` ở `imgsz=960` | Sửa gốc rễ việc vạch kẻ vẽ dày 1.35× |
| 5 | 🚨 **Hiệu chuẩn intrinsics camera** | **Đường găng cho TTC.** Đo thật khi chưa hiệu chuẩn: depth hình học chỉ cho chiều sâu ở **45% vật thể**, trung vị **33.1 m** — quá xa cho cảnh đường phố |
| 6 | Export TensorRT INT8 + `trtexec` trên Orin | Chốt ngân sách khung hình |
| 7 | Chốt Orin Nano hay NX | `PRD.md`/`PROJECT_BRIEF.md` ghi Nano; `ARCHITECTURE.md`/`DEPLOYMENT.md` ghi NX |
| 8 | Sửa `ARCHITECTURE.md:129` | "60–80 FPS \| 12–15 ms" là mục tiêu chưa kiểm chứng, không phải số đo |
| 9 | Sửa `ARCHITECTURE.md:123` | Tuyên bố "29 nhãn QCVN 41:2019" nhưng dataset là biển Trung Quốc lọc còn 27 class |
| 10 | 🚨 **Gắn IAM role cho EC2** ⬆️ **nâng ưu tiên** | Không chỉ để tiện S3: 29/08 phải nhờ người vào AWS Console bấm Stop vì **không có credential ở bất kỳ đâu** để gọi `ec2 stop-instances`, và `shutdown -h` từ bên trong thì không kiểm được `InstanceInitiatedShutdownBehavior`. Cần quyền `ec2:StopInstances` + `ec2:DescribeInstanceAttribute` |
| 11 | **Sửa `sem_yolo26s/predict.py:90-93`** | Cùng lỗi phủ màu làm tối cả ảnh 35% (D.16); sửa xong nên render lại video demo |
| 12 | **Build thử Docker** | Cần `sudo usermod -aG docker $USER`. Xem C.8 |
| 13 | ~~Head **P2/4** cho model biển báo~~ ⬇️ **hạ ưu tiên** | Pha tắt mosaic đã lấy lại 2,0–5,9 điểm cho đúng 4 class đó (D.18). Cần chẩn đoán lại trước khi bỏ ~10h train lại |
| 14 | ~~Thêm negative cho `w_roadworks`~~ ⬇️ **hạ ưu tiên** | Precision đã tự lên **0.573 → 0.690** sau pha tắt mosaic, không thêm ảnh nào |
| 15 | Đo lại v2 (YOLOPv2) ở **@640/30 Hz** | Cấu hình này trước đây bị loại thẳng vì ngân sách; ưu tiên đã đổi sang độ chính xác nên cần đo |
| 16 | ~~Pha tắt mosaic cho `detection_yolo26s` v2~~ | ❌ **ĐÃ THỬ, KHÔNG ĂN** — dừng ở ep5/12, −0,76 mAP50-95, giảm đơn điệu. Xem C.2 + D.18. **Đừng thử lại** trừ khi sửa được trần độ phân giải của đèn |
| 17 | Chẩn đoán hộp lỏng còn lại của biển báo | `pedestrian_crossing` mAP50 0.972 / mAP50-95 **0.564** — chênh 41 điểm. 3/4 class tệ nhất là biển **chữ nhật**, không phải tam giác → **không** phải bài toán P2/4 |
| 18 | Tự chạy `evaluate.py` ở cuối script train | D.19 — đã làm cho lượt `phase2_v2_nomosaic` (`~/run_v2_nomosaic.sh`); nên đưa hẳn vào `train.py` |
| 19 | **Stop EC2 khi không train** | Instance `i-07740dd1e7fa4675e` nằm không sau 19:30 UTC 28/08. Lưu ý `/opt/dlami/nvme` là **ephemeral** — mất dữ liệu khi Stop |

---

## PHẦN F — Bản đồ tệp

```
training/
├── AWS_EC2_TRAINING_LOG.md          ← tài liệu này
├── LAYER1_MODEL_PLAN.md             ← kế hoạch tổng thể 4 model
├── all_report/                      ← toàn bộ số đo
│   ├── README.md                    ← tóm tắt điều hành + ngân sách Jetson
│   ├── temporal_stability.md        ← phân tích nhấp nháy bbox
│   ├── models/<tên>/README.md       ← từng model
│   └── datasets/traffic_signs_vn/
├── head_traffic_signs_yolo26/       ← biển báo (train/evaluate/predict + weights)
├── detection_yolo26s/               ← xe/người/đèn
│   └── TRAINING_REPORT.md           ← ⭐ kết quả + chẩn đoán + 9 thay đổi cho v2
├── sem_yolo26s/                     ← drivable + vạch kẻ
├── report_yolo26/                   ← benchmark 4 model gốc + weights pretrained
├── layer1_pipeline/                 ← ⭐ Tầng 1 hợp nhất (sem_yolo26s) + ByteTrack
│   ├── tracking.py                  ← Tầng 2, ByteTrack thuần numpy
│   ├── lanes.py                     ← mặt nạ -> hình học làn, cổng theo mét
│   └── weights/                     ← 4 file .pt (copy thật, .gitignore chặn)
└── layer1_pipeline_v2/              ← ⭐ như trên nhưng dùng YOLOPv2, + OCR + Docker
    ├── yolopv2.py                   ← bọc YOLOPv2, chỉ lấy 2 nhánh seg
    ├── sign_ocr.py                  ← PP-OCRv3 đọc số + bỏ phiếu theo track
    └── Dockerfile / docker-compose.yml

tools/dataset_processor/
├── filter_tt100k_vn.py              ← TT100K → 27 class QCVN
├── prepare_bdd100k_det.py           ← BDD100k → 7 class, lấy mẫu theo chất lượng
├── prepare_bdd100k_sem.py           ← BDD100k → 4 class semantic
├── oversample_list.py               ← nhân bản class hiếm theo ngân sách slot/epoch
├── downscale_dataset.py             ← hạ ảnh offline
└── visualize_dataset.py             ← vẽ nhãn lên ảnh (bbox + mask)

data/RoadWatch_Dataset/
├── traffic_signs_vn/  traffic_signs_vn_1280/
├── detection_bdd7/
└── sem_bdd4/
```
