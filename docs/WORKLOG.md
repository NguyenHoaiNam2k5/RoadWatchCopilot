# Worklog — Team RoadWatch Copilot

> Ghi lại tất cả công việc đã làm theo ngày. Ai làm gì, kết quả gì.

---

## 2026-08-04

| Member          | Task                                                                | Status  | Output                                              | Time |
| --------------- | ------------------------------------------------------------------- | ------- | --------------------------------------------------- | ---- |
| Nguyễn Hoài Nam | Khảo sát kiến trúc project và quy trình thêm module mới             | ✅ Done | Xác định luồng phát triển, code và kiểm thử         | 30m  |
| Nguyễn Hoài Nam | Chọn Depth Anything V2 và xây dựng pipeline monocular depth ban đầu | ✅ Done | Hỗ trợ inference ảnh/video và đánh giá ground truth | 1.5h |
| Nguyễn Hoài Nam | Bổ sung UI demo video theo từng frame                               | ✅ Done | Hiển thị depth ngay khi frame hoàn tất inference    | 30m  |

**Tổng kết ngày:** Khởi tạo module Monocular Depth và demo video đầu tiên.

---

## 2026-08-05

| Member          | Task                                            | Status  | Output                                     | Time |
| --------------- | ----------------------------------------------- | ------- | ------------------------------------------ | ---- |
| Nguyễn Hoài Nam | Chuẩn hóa môi trường CUDA và video realtime     | ✅ Done | Hỗ trợ video, webcam/camera ID và RTSP     | 1h   |
| Nguyễn Hoài Nam | Xuất model ONNX và khảo sát triển khai AWS Edge | ✅ Done | Quy trình chạy trên Windows, Ubuntu và EC2 | 1h   |
| Nguyễn Hoài Nam | Chuyển benchmark sang KITTI Depth Prediction    | ✅ Done | Output `uint16`, `depth_m = pixel / 256`   | 30m  |

**Tổng kết ngày:** Hoàn thiện nền tảng CUDA/ONNX và chọn KITTI làm benchmark chính.

---

## 2026-08-06

| Member          | Task                                         | Status  | Output                                                        | Time |
| --------------- | -------------------------------------------- | ------- | ------------------------------------------------------------- | ---- |
| Nguyễn Hoài Nam | Chuẩn hóa input/output theo KITTI `1216×352` | ✅ Done | Validate ảnh và xuất depth PNG đúng benchmark                 | 30m  |
| Nguyễn Hoài Nam | Xây dựng evaluator cho KITTI validation      | ✅ Done | MAE, RMSE, AbsRel, SqRel, SILog, δ1/δ2/δ3 và các metrics khác | 1h   |
| Nguyễn Hoài Nam | Bổ sung batch inference và đo latency        | ✅ Done | Mean/p50/p95, throughput và JSON report                       | 1h   |

**Tổng kết ngày:** Hoàn thiện pipeline inference và evaluation nghiêm ngặt theo KITTI.

---

## 2026-08-07

| Member          | Task                                               | Status  | Output                                    | Time |
| --------------- | -------------------------------------------------- | ------- | ----------------------------------------- | ---- |
| Nguyễn Hoài Nam | Bổ sung AbsRel theo khoảng 0–20/30/50 m            | ✅ Done | Báo cáo sai số theo từng vùng khoảng cách | 30m  |
| Nguyễn Hoài Nam | Tích hợp checkpoint Depth Anything V2 đã fine-tune | ✅ Done | Cho phép chọn model local bằng `--model`  | 1h   |

**Tổng kết ngày:** Mở rộng metrics và đưa checkpoint fine-tuned vào pipeline.

---

## 2026-08-08

| Member          | Task                                     | Status  | Output                                                               | Time |
| --------------- | ---------------------------------------- | ------- | -------------------------------------------------------------------- | ---- |
| Agent | Thiết lập YOLOPv2 Docker Inference | ✅ Done | Dockerfile & scripts | 1h |
| Agent | Tải video demo & fix lỗi dependency | ✅ Done | /runs_output/ | 0.5h |
| Nguyễn Hoài Nam | Tối ưu pipeline video và đo FPS          | ✅ Done | Fast processor, input `518×294`/`448×252`, model FPS và pipeline FPS | 1h   |
| Nguyễn Hoài Nam | Xuất ONNX FP16 và chạy ONNX Runtime CUDA | ✅ Done | Luồng deployment riêng, kiểm tra `CUDAExecutionProvider`             | 1h   |
| Nguyễn Hoài Nam | Đánh giá chất lượng ONNX FP16            | ✅ Done | Phân tích ảnh hưởng của resize và FP16 đến accuracy                  | 1h   |

**Tổng kết ngày:** Hoàn thiện pipeline chạy inference YOLOPv2 bằng Docker, tối ưu luồng video và thử nghiệm deployment ONNX FP16.

---

## 2026-08-09

| Member          | Task                                 | Status  | Output                                                                                           | Time |
| --------------- | ------------------------------------ | ------- | ------------------------------------------------------------------------------------------------ | ---- |
| Nguyễn Hoài Nam | Docker hóa monocular depth inference | ✅ Done | [`training/module_monocular_depth`](../training/module_monocular_depth/README.md) hỗ trợ CPU/GPU | 1h   |

**Tổng kết ngày:** Hoàn thiện module Docker inference, evaluation và cấu hình GPU.
