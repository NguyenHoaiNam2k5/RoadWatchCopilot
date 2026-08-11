
# Worklog — Team RoadWatch Copilot

> Ghi lại tất cả công việc đã làm theo ngày. Ai làm gì, kết quả gì.

---

## 2026-08-04

| Member          | Task                                                                | Status  | Output                                              | Time |
| --------------- | ------------------------------------------------------------------- | ------- | --------------------------------------------------- | ---- |
| Nguyễn Hoài Nam | Khảo sát kiến trúc project và quy trình thêm module mới             | ✅ Done | Xác định luồng phát triển, code và kiểm thử         | 30m  |
| Nguyễn Hoài Nam | Chọn Depth Anything V2 và xây dựng pipeline monocular depth ban đầu | ✅ Done | Hỗ trợ inference ảnh/video và đánh giá ground truth | 1.5h |
| Nguyễn Hoài Nam | Bổ sung UI demo video theo từng frame                               | ✅ Done | Hiển thị depth ngay khi frame hoàn tất inference    | 30m  |
| Đỗ Trung Kiên | Lập kế hoạch MVP nhận diện vạch đường từ video trên AWS ARM64 | ✅ Done | Xác định flow UFLDv2 → ONNX Runtime CPU → Docker → video overlay, kèm checklist smoke test và metrics | 3.5h |

**Tổng kết ngày:**

- **Nguyễn Hoài Nam:** Khởi tạo module Monocular Depth và demo video đầu tiên.
- **Đỗ Trung Kiên:** Đã xác định được lane detection và các khái niệm nền tảng cần học. Chuẩn bị chạy pipeline UFLDv2 trên video thực tế.

---

## 2026-08-05

| Member          | Task                                            | Status  | Output                                     | Time |
| --------------- | ----------------------------------------------- | ------- | ------------------------------------------ | ---- |
| Nguyễn Hoài Nam | Chuẩn hóa môi trường CUDA và video realtime     | ✅ Done | Hỗ trợ video, webcam/camera ID và RTSP     | 1h   |
| Nguyễn Hoài Nam | Xuất model ONNX và khảo sát triển khai AWS Edge | ✅ Done | Quy trình chạy trên Windows, Ubuntu và EC2 | 1h   |
| Nguyễn Hoài Nam | Chuyển benchmark sang KITTI Depth Prediction    | ✅ Done | Output `uint16`, `depth_m = pixel / 256`   | 30m  |
| Đỗ Trung Kiên | Rà soát và sửa pipeline UFLDv2 hiện có trên AWS ARM64, chạy inference trên input video | ✅ Done | Xác định lỗi nằm ở config, preprocessing và decoder; nhận output có thể hiện vạch lane. | 3.5h |


**Tổng kết ngày:**

- **Nguyễn Hoài Nam:** Hoàn thiện nền tảng CUDA/ONNX và chọn KITTI làm benchmark chính.
- **Đỗ Trung Kiên:** Đã sửa đúng config, preprocessing và decoder của UFLDv2, chạy được video có lane overlay trên AWS ARM64.

---

## 2026-08-06

| Member          | Task                                         | Status  | Output                                                        | Time |
| --------------- | -------------------------------------------- | ------- | ------------------------------------------------------------- | ---- |
| Nguyễn Hoài Nam | Chuẩn hóa input/output theo KITTI `1216×352` | ✅ Done | Validate ảnh và xuất depth PNG đúng benchmark                 | 30m  |
| Nguyễn Hoài Nam | Xây dựng evaluator cho KITTI validation      | ✅ Done | MAE, RMSE, AbsRel, SqRel, SILog, δ1/δ2/δ3 và các metrics khác | 1h   |
| Nguyễn Hoài Nam | Bổ sung batch inference và đo latency        | ✅ Done | Mean/p50/p95, throughput và JSON report                       | 1h   |
| Đỗ Trung Kiên | Thử nghiệm thêm CLRNet/CLRKDNet và UFLDv2 self-export để so sánh với model đang dùng | ✅ Done | Tách được yêu cầu runtime của từng kiến trúc, thử checkpoint và tạo các output video để so sánh khả năng bám lane | 2h |

**Tổng kết ngày:**

- **Nguyễn Hoài Nam:** Hoàn thiện pipeline inference và evaluation nghiêm ngặt theo KITTI.
- **Đỗ Trung Kiên:** Đã có thêm kết quả từ CLRNet/CLRKDNet và UFLDv2 self-export để đối chiếu. Model UFLDv2 cho cảm giác tốt hơn, với tốc độ nhanh hơn.

---

## 2026-08-07

| Member          | Task                                               | Status  | Output                                    | Time |
| --------------- | -------------------------------------------------- | ------- | ----------------------------------------- | ---- |
| Nguyễn Hoài Nam | Bổ sung AbsRel theo khoảng 0–20/30/50 m            | ✅ Done | Báo cáo sai số theo từng vùng khoảng cách | 30m  |
| Nguyễn Hoài Nam | Tích hợp checkpoint Depth Anything V2 đã fine-tune | ✅ Done | Cho phép chọn model local bằng `--model`  | 1h   |
| Đỗ Trung Kiên | Chuẩn hóa notebook export/inference UFLDv2 và xử lý lỗi CUDA/ONNX Runtime trên Kaggle | ✅ Done | Làm rõ phiên bản CUDA, ONNX Runtime, NumPy và cách dùng đúng checkpoint CULane ResNet18 | 2h |
| Đỗ Trung Kiên | Thiết lập quy trình đánh giá CULane và nghiên cứu hướng fine-tune | ✅ Done | Kiểm tra format prediction, test list, evaluator view/symlink và config theo dataset; ghi nhận các điểm cần hoàn thiện trước khi fine-tune | 2.5h |

**Tổng kết ngày:**

- **Nguyễn Hoài Nam:** Mở rộng metrics và đưa checkpoint fine-tuned vào pipeline.
- **Đỗ Trung Kiên:** Đã làm rõ môi trường export/inference và quy trình đánh giá CULane cho UFLDv2. 

---

## 2026-08-08

| Member          | Task                                     | Status  | Output                                                               | Time |
| --------------- | ---------------------------------------- | ------- | -------------------------------------------------------------------- | ---- |
| Agent | Thiết lập YOLOPv2 Docker Inference | ✅ Done | Dockerfile & scripts | 1h |
| Agent | Tải video demo & fix lỗi dependency | ✅ Done | /runs_output/ | 0.5h |
| Nguyễn Hoài Nam | Tối ưu pipeline video và đo FPS          | ✅ Done | Fast processor, input `518×294`/`448×252`, model FPS và pipeline FPS | 1h   |
| Nguyễn Hoài Nam | Xuất ONNX FP16 và chạy ONNX Runtime CUDA | ✅ Done | Luồng deployment riêng, kiểm tra `CUDAExecutionProvider`             | 1h   |
| Nguyễn Hoài Nam | Đánh giá chất lượng ONNX FP16            | ✅ Done | Phân tích ảnh hưởng của resize và FP16 đến accuracy                  | 1h   |

**Tổng kết ngày:**

- **Nguyễn Hoài Nam:** Hoàn thiện pipeline chạy inference YOLOPv2 bằng Docker, tối ưu luồng video và thử nghiệm deployment ONNX FP16.

---

## 2026-08-09

| Member          | Task                                 | Status  | Output                                                                                           | Time |
| --------------- | ------------------------------------ | ------- | ------------------------------------------------------------------------------------------------ | ---- |
| Nguyễn Hoài Nam | Docker hóa monocular depth inference | ✅ Done | [`training/module_monocular_depth`](../training/module_monocular_depth/README.md) hỗ trợ CPU/GPU | 1h   |
| Đỗ Trung Kiên | Phân tích kiến trúc bốn tầng mới của RoadWatch Copilot | ✅ Done | Chuẩn bị cho công việc ở tầng 4 (SLM) | 2.5h |

**Tổng kết ngày:**

- **Nguyễn Hoài Nam:** Hoàn thiện module Docker inference, evaluation và cấu hình GPU.
- **Đỗ Trung Kiên:** Xác định hướng thực hiện tiếp theo cho tầng SLM chạy offline.

---

## 2026-08-11

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Agent | Triển khai RoadWatch Layer 4 Phase 1 | ✅ Done | Frame replay, Event Gate, Prompt Generator và 24 test Phase 1; regression 27/27 pass | 0.5h |
| Agent | Triển khai RoadWatch Layer 4 Phase 2 | ✅ Done | Fake/local llama-server, cancel semantics, Output Guard, fallback và smoke test opt-in | 0.75h |
| Agent | Triển khai RoadWatch Layer 4 Phase 3 | ✅ Done | Fake/Piper TTS, Audio Arbiter, interrupt, mute watcher và manual scripts | 0.75h |
| Agent | Triển khai RoadWatch Layer 4 Phase 4 | ✅ Done | Orchestrator, CLI, E2E race tests, Docker CPU local và offline/manual acceptance | 1h |

**Tổng kết ngày:**

- **Agent:** Hoàn thành pipeline frame-to-event nền tảng; mock 150 frame tạo đúng một P2 alert và một critical transition mà không cần SLM/TTS/model.
- **Agent:** Hoàn thành backend SLM/TTS thật phía sau protocol, test fake deterministic và đường chạy smoke/manual không tự tải artifact.
- **Agent:** Hoàn thiện Layer 4 end-to-end; critical path hủy SLM/TTS và dừng voice, Docker dùng model/voice mount ngoài Git.
