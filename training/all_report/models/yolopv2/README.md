# YOLOPv2 — Làn đường + Vùng chạy được

**Trạng thái:** Đã chạy được từ trước phiên này. **Có thể thay bằng
[`yolo26s-sem`](../yolo26s-sem/).**

## Đầu ra

Xuất JSONL 3,631 frame với cấu trúc đầy đủ:

```json
{"frame_metadata": {...}, "scene_understanding": {"weather","lighting"},
 "objects": [{"class_name","confidence","bbox","depth_z"}], "lanes": [...]}
```

Đây là model duy nhất trong dự án đã cho ra **cả detection, làn đường, vùng chạy
được và `depth_z` trong một lượt** — nên nó từng là ứng viên chính cho Tầng 1.

## Vì sao nên thay bằng `yolo26s-sem`

| | YOLOPv2 | yolo26s-sem |
|---|---:|---:|
| Tham số | 38.9M (E-ELAN) | **6.49M** |
| Latency @640 (3060 FP16) | ~20–25 ms (ước) | **5.57 ms** (đo) |
| Framework | Riêng, code ngoài | Ultralytics chuẩn |
| Export TensorRT | Tự lo | Có sẵn |

Thay YOLOPv2 bằng `yolo26s-sem` là lý do chính khiến ngân sách Jetson giảm từ
~25 ms xuống ~18 ms trong ước tính, và khiến **Orin Nano quay lại tầm với** —
trước đó đã kết luận Nano không gánh nổi.

**Nhưng:** `yolo26s-sem` chưa có class vạch kẻ đường (Cityscapes không có). Nên
**giữ YOLOPv2 chạy được cho tới khi fine-tune xong `-sem` cho lane.** Đừng gỡ sớm.

Kết quả: `training/report_yolopv2/outputs/test_video_01_hd_perception.jsonl`
