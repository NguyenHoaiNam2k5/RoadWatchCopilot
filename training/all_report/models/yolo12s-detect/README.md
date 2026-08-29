# yolo12s-detect — Đối chứng

Baseline để so sánh công bằng với [`yolo26s-detect`](../yolo26s-detect/): **cùng
video, cùng đoạn frame, cùng máy, cùng imgsz/conf/iou**.

## Latency (RTX 3060, FP16, 640, frame 900–1800)

| mean | p50 | p95 | FPS lý thuyết | Params |
|---:|---:|---:|---:|---:|
| 7.24 ms | 7.06 | 8.15 | 138.2 | 9.26M |

→ **YOLO26 nhanh hơn 16%** ở cùng số tham số.

## Hai file

- [`benchmark.json`](benchmark.json) — chạy trong phiên này, đối chứng trực tiếp
- [`coco_video_report.json`](coco_video_report.json) — run cũ của nhóm (2,100 frame đầu)

## Ghi chú quan trọng về run cũ

Report cũ cho **395 traffic light / 2,100 frame** và từng bị hiểu nhầm là yolo26s
kém hơn. Thực tế: **đèn giao thông trong `test_video3.mp4` nằm gần như trọn ở
frame 900–1800**.

| Khoảng frame | Số traffic light |
|---|---:|
| 0–299 | 3 |
| 900–1199 | 162 |
| 1200–1499 | 190 |
| 1500–1799 | 40 |

Đo từ frame 0 sẽ đo đúng latency nhưng **không thấy đèn nào**. Mọi benchmark sau
đó đều dùng cửa sổ frame 900–1800.
