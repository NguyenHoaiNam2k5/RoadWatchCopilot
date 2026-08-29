# YOLOv12s baseline

Gói báo cáo độc lập cho mô hình YOLOv12s.

## Thành phần

- `model.pt`: trọng số YOLOv12s.
- `infer_video.py`: chương trình nhận diện video, vẽ bbox và ghi JSON/JSONL.
- `outputs/`: video và dữ liệu nhận diện đã tạo tại thời điểm đóng gói.
- `report.json`: thông tin kiểm chứng model và đầu ra.
- `MANIFEST.sha256`: checksum để kiểm tra các file quan trọng sau khi sao chép.

## Chạy ngay trong dự án

Từ thư mục gốc `/home/t9/code/P-162`:

```bash
python3 training/report_yolov12s/infer_video.py
```

Lệnh trên mặc định đọc `data/test/test_video3.mp4`, dùng `model.pt` trong gói và ghi kết quả mới vào `outputs/test_video3_detected.mp4`.

Chạy với video khác:

```bash
python3 training/report_yolov12s/infer_video.py \
  --source /duong/dan/video.mp4 \
  --output training/report_yolov12s/outputs/video_detected.mp4
```

Smoke test nhanh 8 frame trên CPU:

```bash
python3 training/report_yolov12s/infer_video.py \
  --device cpu --batch 4 --max-frames 8 \
  --output /tmp/yolov12s_smoke.mp4
```

## Kết quả video hiện có

Video `outputs/test_video3_detected_partial_70s.mp4` hợp lệ, có 2.100 frame ở 1920x1080, 30 FPS, tương ứng 70 giây. Đây là kết quả một phần vì tiến trình đã được dừng theo yêu cầu trước khi xử lý hết video nguồn 5.402 frame.

Trong đoạn đã xử lý có 12.843 detection. Chi tiết từng frame nằm trong `outputs/test_video3_detections_partial_70s.jsonl`.

## Môi trường đã kiểm chứng

```bash
python3 -m pip install -r training/report_yolov12s/requirements.txt
```

Kiểm tra tính toàn vẹn của gói:

```bash
cd training/report_yolov12s
sha256sum -c MANIFEST.sha256
```
