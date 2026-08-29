# Head Biển báo — YOLO26s chuyên biệt

Model **chỉ nhận diện biển báo giao thông** (27 class theo QCVN 41:2019), tách
riêng khỏi detector phương tiện/đèn. Xem phần *Vì sao tách* bên dưới.

## Môi trường

⚠️ **Bắt buộc dùng `/usr/bin/python3.14`.** Venv `edge_agent/.venv` đang active
nhưng không có ultralytics; bộ đầy đủ (ultralytics 8.4.129, torch 2.13.0+cu130)
nằm ở user site-packages và venv chặn nó qua `ENABLE_USER_SITE=False`.

## Chạy

```bash
cd training/head_traffic_signs_yolo26

# 1. Kiểm tra pipeline (3 epoch / 8% dữ liệu / imgsz 640)
/usr/bin/python3.14 train.py --smoke

# 2. Train thật
/usr/bin/python3.14 train.py --epochs 100

# 3. Bản P2/4 cho biển báo ở xa (chậm hơn, bắt vật nhỏ tốt hơn)
/usr/bin/python3.14 train.py --p2 --epochs 100

# 4. Đánh giá — đọc bảng per-class, không chỉ mAP tổng
/usr/bin/python3.14 evaluate.py --weights runs/signs/weights/best.pt

# 5. Chạy thử lên video
/usr/bin/python3.14 predict.py --weights runs/signs/weights/best.pt \
    --source ../../data/test/test_video3.mp4 --frames 900
```

## Dữ liệu

`data/RoadWatch_Dataset/traffic_signs_vn/` — 10,102 ảnh / 24,870 box / 27 class,
sinh bởi `tools/dataset_processor/filter_tt100k_vn.py`. Đã kiểm: 0 sai format,
0 box vượt biên, 0 rò rỉ train/val.

## Ba quyết định cấu hình quan trọng

**1. `fliplr = 0.0` — không được đổi.**
Mặc định Ultralytics lật ngang 50% số ảnh. Dataset này có `no_left_turn` và
`no_right_turn` là hai class riêng, cùng `direction_mandatory`, `lane_bicycle`,
`lane_motor` đều mang mũi tên có hướng. Lật ngang sẽ **sinh ra nhãn sai** — dạy
model rằng biển cấm rẽ trái trông giống biển cấm rẽ phải.

**2. `imgsz = 1280`.**
Biển báo trung vị chỉ ~36px trên ảnh gốc 2048px. Ở imgsz 640 thì còn ~11px,
mất chi tiết pictogram. Đo trên RTX 3060: yolo26s ở 1280 tốn 12.07 ms/frame
(xem `training/report_yolo26/README.md`).

**3. `hsv_h = 0.010`, `erasing = 0.0`, `mixup = 0.0`.**
Màu là ngữ nghĩa của biển báo (viền đỏ = cấm, nền xanh = hiệu lệnh), nên không
được dịch hue nhiều. `erasing` che mất pictogram thì nhãn còn lại là sai.

## Vì sao tách riêng khỏi detector phương tiện

Không gộp 27 class biển báo vào `yolo26s` chung với xe/người/đèn, vì **nhãn
khuyết**: BDD100k có nhãn xe và đèn nhưng *không gán nhãn biển báo* (dù ảnh có
biển), TT100K có nhãn biển nhưng *không gán nhãn xe*. Train hợp nhất sẽ dạy
model bỏ sót một cách có hệ thống.

Về tốc độ thì gộp hay tách gần như bằng nhau (đo thật: gộp @960 30 Hz = 15.8
ms/frame; tách detect@640 30Hz + biển@960 6Hz = 15.8 ms/frame). Lý do tách là
chất lượng nhãn, không phải hiệu năng.

Đèn giao thông thì **nên** gộp vào detector phương tiện — BDD100k gán nhãn cả
hai trên cùng ảnh nên không có vấn đề nhãn khuyết.

## Hạn chế còn tồn tại

**Domain chưa đúng.** TT100K là ảnh **street-view panorama 2048×2048 của Trung
Quốc**, không phải camera hành trình Việt Nam: FOV siêu rộng, méo thùng, hướng
nhìn tuỳ ý, thấy cả bóng giàn camera. Camera hành trình có FOV 60–90°, hướng
trước cố định, biển tiến thẳng vào và to dần.

Bộ lọc đã loại biển mang chữ Hán (`ps` 停, `pg` 让, `w30` 慢, `p18` 三轮汽车)
nên **taxonomy** đã hợp Việt Nam. Nhưng **phân bố ảnh** thì chưa.

→ Model train ở đây là **pretrain tốt**, chưa phải model xuất xưởng. Bắt buộc
fine-tune tiếp trên ảnh dashcam Việt Nam (Zalo AI Challenge 2020, hoặc tự gán
nhãn vài nghìn frame từ `data/test/`).

**Nhãn khuyết nội bộ.** 9 nhóm biển bị loại có chủ đích vẫn *hiện diện trong
ảnh* mà không có nhãn. Đây là nguồn false negative nhẹ. Chấp nhận được vì số
lượng nhỏ, nhưng cần biết là nó tồn tại.

**Mất cân bằng 91:1.** `speed_limit` 6,953 box vs `no_vehicles` 76 box. Đọc
bảng per-class của `evaluate.py`, đừng tin mỗi con số mAP tổng.

## Cấu trúc

```
head_traffic_signs_yolo26/
├── train.py       # training Ultralytics tiêu chuẩn, augment riêng cho biển báo
├── evaluate.py    # mAP tổng + bảng per-class, cảnh báo class yếu
├── predict.py     # chạy lên ảnh/thư mục/video, đo latency GPU thuần
├── runs/          # kết quả training (không commit)
└── outputs/       # kết quả predict (không commit)
```
