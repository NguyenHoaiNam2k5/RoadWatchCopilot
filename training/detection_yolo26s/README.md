# detection_yolo26s — Xe / Người / Đèn giao thông (7 class)

Model chạy **30 Hz**, cấp đầu vào cho ByteTrack, TTC và toàn bộ Tầng 3.
Đây là model quan trọng nhất của Tầng 1 — xem [`../LAYER1_MODEL_PLAN.md`](../LAYER1_MODEL_PLAN.md).

## Class

```
0 person        ← person + rider
1 two_wheeler   ← motor + bike
2 car
3 large_vehicle ← truck + bus + train
4 tl_red        ┐
5 tl_yellow     ├ traffic light, tách theo màu
6 tl_green      ┘
```

**Không có `traffic_sign`** — `sign_traffic_yolo26s` đã làm việc đó (mAP50 0.9436).
Biển báo vẫn nằm trong ảnh nhưng không gán nhãn, tức được học như **background** —
đúng ý đồ, và còn giúp giảm nhầm biển thành đèn giao thông.

Dữ liệu: `data/RoadWatch_Dataset/detection_bdd7/` (7,000 train / 2,000 val,
154,107 box). Sinh bởi `tools/dataset_processor/prepare_bdd100k_det.py`.

## Chạy

```bash
# Máy local: BẮT BUỘC /usr/bin/python3.14 (venv edge_agent/.venv không có ultralytics)
/usr/bin/python3.14 train.py --smoke        # kiểm tra pipeline, ~5 phút

# Train thật
python3 train.py --imgsz 960 --batch 16 --epochs1 5 --epochs2 60

# Chỉ một pha
python3 train.py --phase 1
python3 train.py --phase 2 --from-weights runs/phase1/weights/best.pt

python3 evaluate.py --weights weights/BEST_sem_bdd4_ep13.pt
python3 predict.py --weights weights/BEST_sem_bdd4_ep13.pt \
    --source ../../data/test/test_video_01_hd.mp4 --frames 900
```

## Hai pha — điểm mấu chốt

| Pha | `freeze` | `lr0` | epochs | `close_mosaic` | Mục đích |
|---|---|---:|---:|---|---|
| **1** | `10` (backbone) | 0.01 | 5 | 0 | Head 7 class mới học trên feature ổn định |
| **2** | **không** | **0.001** | 60 | 15 | Toàn mạng tinh chỉnh về domain lái xe |

Pha 1 cần thiết vì head mới khởi tạo ngẫu nhiên tạo gradient rất lớn ở epoch đầu
(model biển báo: `cls = 6.527` ở epoch 1). Mở backbone ngay sẽ phá feature COCO.

> ⚠️ **Khác hoàn toàn sai lầm HydraNet.** HydraNet đóng băng **vĩnh viễn** → Head 2
> collapse. Ở đây đóng băng **tạm thời rồi mở**.

### Cách kiểm tra freeze thật sự hoạt động

Đọc log pha 1, phải thấy:

```
Freezing layer 'model.0.conv.weight'
...
Freezing layer 'model.9.cv2.bn.bias'
```

Và **không được có** dòng:

```
setting 'requires_grad=True' for frozen layer '...'
```

Dòng đó (`ultralytics/engine/trainer.py:352`) là cơ chế đã âm thầm phá HydraNet
Head 3 — Ultralytics bật lại gradient cho mọi tham số không khớp tên `model.N.*`.
Với model YOLO chuẩn thì không xảy ra, nhưng vẫn phải xác nhận.

## Ba quyết định augmentation

**`fliplr = 0.5` — BẬT.** Ngược với model biển báo. Xe, người, đèn đối xứng qua
trục dọc nên lật ngang không đổi nhãn. (Model biển báo phải tắt vì có
`no_left_turn` / `no_right_turn` riêng biệt. **Đừng copy nhầm config giữa hai model.**)

**`hsv_h = 0.010`.** Màu đèn **chính là nhãn** (`tl_red`/`tl_yellow`/`tl_green`).
Dịch hue nhiều là phá nhãn.

**`erasing = 0.0`, `degrees = 0.0`.** Erasing có thể xoá mất bóng đèn nhỏ → mất
luôn thông tin màu. Camera hành trình gắn cố định nên không cần xoay.

## Kết quả smoke test local (RTX 3060)

2+2 epoch / 5% dữ liệu / imgsz 640 — chỉ để kiểm tra pipeline:

| Kiểm tra | Kết quả |
|---|---|
| Head 7 class | `Overriding model.yaml nc=80 with nc=7` ✅ |
| Transfer weights | `Transferred 708/708 items` ✅ |
| Freeze pha 1 | `model.0` → `model.9`, đúng 10 layer ✅ |
| Cảnh báo un-freeze | **0** ✅ |
| Pha 2 đã mở | 0 layer freeze ✅ |
| Chuyển pha | mAP50 0.2336 → 0.2606, không tụt về 0 ✅ |
| Latency @640 | 5.28 ms (p95 5.91) |

## Kỳ vọng khi train thật

Mất cân bằng trong subset: `car` 42.31% vs `tl_yellow` 1.91% — tỉ lệ **22:1**.

**Đọc bảng per-class của `evaluate.py`, đừng tin mAP tổng.** Hai class `person`
(33.34%) và `car` (42.31%) chiếm 75.65% số box nên sẽ kéo mAP tổng lên.

Kinh nghiệm từ model biển báo đáng mừng: class `no_vehicles` chỉ 58 ảnh train mà
đạt mAP50 0.992 vì khác biệt rõ về thị giác. **Đèn vàng khác biệt rõ về màu**, nên
nhiều khả năng ổn — nhưng phải xác nhận bằng số.

## 🚨 Hạn chế đã biết: `two_wheeler` chủ yếu là XE ĐẠP

BDD100k có `bike` 7,227 vs `motor` 3,002 — **70% là xe đạp**, và là xe đạp Mỹ.
Ảnh kiểm chứng (`data/visualization/bdd8_two_wheeler.jpg`) cho thấy người đạp xe ở
New York, không phải xe máy Việt Nam.

Xe máy Việt Nam khác hoàn toàn: tốc độ, dáng ngồi, thường chở thêm người/hàng, đi
thành đàn dày đặc.

→ Model này là **pretrain**, không phải bản xuất xưởng. Bắt buộc bổ sung dữ liệu xe
máy Việt Nam. Đây là khoảng trống lớn nhất của toàn bộ Tầng 1.
