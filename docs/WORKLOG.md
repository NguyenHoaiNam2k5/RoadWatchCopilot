
# Worklog — Team RoadWatch Copilot

> Ghi lại tất cả công việc đã làm theo ngày. Ai làm gì, kết quả gì.

---

## 2026-08-02

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Khởi tạo bộ tài liệu nền của dự án | ✅ Done | `PRD.md`, `PROJECT_BRIEF.md`, `ARCHITECTURE.md`, `CONTRIBUTING.md`, `WORKLOG.md`, README các module | — |
| Trịnh Quốc Trọng | Lập kế hoạch dự án và quy ước làm việc | ✅ Done | `PROJECT_PLAN.md` (OKR, Data Strategy, MLOps release tactics, LDW); `docker-compose.yml`, `edge_agent/Dockerfile`, quy ước commit có đánh version | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Dựng nền tài liệu và quy ước cho cả nhóm — kiến trúc, PRD, kế hoạch và luật commit.

---

## 2026-08-03

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Chốt thiết bị biên Jetson Orin Nano và sắp lại lộ trình theo mức ưu tiên | ✅ Done | `PRD.md`, `PROJECT_BRIEF.md`, `PROJECT_PLAN.md`, `CONTRIBUTING.md`, README | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Chốt phần cứng đích và sắp lại lộ trình theo mức ưu tiên.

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
| Trịnh Quốc Trọng | Lập thư mục `knowledge` và bảng so sánh dataset benchmark | ✅ Done | [`docs/knowledge/datasets_benchmark.md`](knowledge/datasets_benchmark.md) | — |


**Tổng kết ngày:**

- **Nguyễn Hoài Nam:** Hoàn thiện nền tảng CUDA/ONNX và chọn KITTI làm benchmark chính.
- **Đỗ Trung Kiên:** Đã sửa đúng config, preprocessing và decoder của UFLDv2, chạy được video có lane overlay trên AWS ARM64.
- **Trịnh Quốc Trọng:** Chốt bộ dataset benchmark làm cơ sở lựa chọn dữ liệu huấn luyện.

---

## 2026-08-06

| Member          | Task                                         | Status  | Output                                                        | Time |
| --------------- | -------------------------------------------- | ------- | ------------------------------------------------------------- | ---- |
| Nguyễn Hoài Nam | Chuẩn hóa input/output theo KITTI `1216×352` | ✅ Done | Validate ảnh và xuất depth PNG đúng benchmark                 | 30m  |
| Nguyễn Hoài Nam | Xây dựng evaluator cho KITTI validation      | ✅ Done | MAE, RMSE, AbsRel, SqRel, SILog, δ1/δ2/δ3 và các metrics khác | 1h   |
| Nguyễn Hoài Nam | Bổ sung batch inference và đo latency        | ✅ Done | Mean/p50/p95, throughput và JSON report                       | 1h   |
| Đỗ Trung Kiên | Thử nghiệm thêm CLRNet/CLRKDNet và UFLDv2 self-export để so sánh với model đang dùng | ✅ Done | Tách được yêu cầu runtime của từng kiến trúc, thử checkpoint và tạo các output video để so sánh khả năng bám lane | 2h |
| Trịnh Quốc Trọng | Áp kiến trúc Docker modular cho `training/` | ✅ Done | `Dockerfile`, `.dockerignore`, `requirements.txt`, README; cập nhật `CONTRIBUTING.md` | — |

**Tổng kết ngày:**

- **Nguyễn Hoài Nam:** Hoàn thiện pipeline inference và evaluation nghiêm ngặt theo KITTI.
- **Đỗ Trung Kiên:** Đã có thêm kết quả từ CLRNet/CLRKDNet và UFLDv2 self-export để đối chiếu. Model UFLDv2 cho cảm giác tốt hơn, với tốc độ nhanh hơn.
- **Trịnh Quốc Trọng:** Chuẩn hoá quy tắc đóng gói Docker cho toàn bộ module training.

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
| Trịnh Quốc Trọng | Hoàn tất và merge pipeline YOLOPv2 Docker inference (trùng hai dòng *Agent* ở trên) | ✅ Done | [`training/module_yolopv2`](../training/module_yolopv2/) — `demo.py`, `evaluate.py`, `Dockerfile`, script setup/run/eval, `test_pipeline.py`, mock BDD100k · PR #1 | — |

**Tổng kết ngày:**

- **Nguyễn Hoài Nam:** Hoàn thiện pipeline chạy inference YOLOPv2 bằng Docker, tối ưu luồng video và thử nghiệm deployment ONNX FP16.
- **Trịnh Quốc Trọng:** Chốt và merge pipeline YOLOPv2 Docker kèm đường đánh giá và test (PR #1).

---

## 2026-08-09

| Member          | Task                                 | Status  | Output                                                                                           | Time |
| --------------- | ------------------------------------ | ------- | ------------------------------------------------------------------------------------------------ | ---- |
| Nguyễn Hoài Nam | Docker hóa monocular depth inference | ✅ Done | [`training/module_monocular_depth`](../training/module_monocular_depth/README.md) hỗ trợ CPU/GPU | 1h   |
| Đỗ Trung Kiên | Phân tích kiến trúc bốn tầng mới của RoadWatch Copilot | ✅ Done | Chuẩn bị cho công việc ở tầng 4 (SLM) | 2.5h |
| Trịnh Quốc Trọng | Hợp nhất tài liệu kiến trúc 4 tầng và sơ đồ | ✅ Done | `docs/ARCHITECTURE.md` + README các module; gỡ `PROJECT_PLAN.md` không dùng (PR #2, #3, #4) | — |
| Trịnh Quốc Trọng | Bộ sinh mock data theo kịch bản cho Layer 1–3 | ✅ Done | [`tools/mock_generator/`](../tools/mock_generator/) — 3 generator + test, kịch bản 5s chuẩn; sửa lỗi làm tròn TTC (PR #5, #6) | — |
| Trịnh Quốc Trọng | Data Contract bằng Pydantic cho Layer 1→3 và script đánh giá BDD100K | ✅ Done | `edge_agent/src/contracts.py`; bổ sung metric detector trong `evaluate.py` | — |

**Tổng kết ngày:**

- **Nguyễn Hoài Nam:** Hoàn thiện module Docker inference, evaluation và cấu hình GPU.
- **Đỗ Trung Kiên:** Xác định hướng thực hiện tiếp theo cho tầng SLM chạy offline.
- **Trịnh Quốc Trọng:** Khoá giao diện dữ liệu giữa các tầng bằng Pydantic contract, và có mock data để phát triển tầng 2–3 song song khi tầng 1 chưa xong.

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
## 2026-08-12

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Kaggle inference cho YOLOPv2 và trích xuất lane line ra JSON | ✅ Done | `module_yolopv2/kaggle_inference.py`, `run_kaggle.sh`, `demo.py` | — |
| Trịnh Quốc Trọng | Pinhole Model ước lượng `depth_z` kèm test | ✅ Done | `training/module_yolopv2/test_pinhole.py` — Test Case 1 | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Bổ sung ước lượng khoảng cách bằng pinhole model cho nhánh YOLOPv2.

---

## 2026-08-15

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Hoàn thiện pipeline Layer 1 perception và web demo UI | ✅ Done | `edge_agent/src/Layer1/perception.py`, `scripts/run_layer1.py`, vendor YOLOPv2 — 102 file, +6.169/−2.012 | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Layer 1 chạy end-to-end và có giao diện demo trên web.

---

## 2026-08-17

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Containerize frontend/backend và tích hợp telemetry Layer 4 | ✅ Done | `Dockerfile.backend`, `docker-compose.yml`, `pipeline_async.py`, thêm `httpx` — 40 file | — |
| Trịnh Quốc Trọng | Tách web-backend riêng để proxy websocket | ✅ Done | `web_demo/app.py`; xử lý xung đột cổng | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Đóng gói toàn bộ demo bằng Docker và tách lớp proxy websocket khỏi backend chính.

---

## 2026-08-24

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Dựng triển khai phân tán AWS (edge + cloud) | ✅ Done | `docker-compose.edge.yml`, `docker-compose.cloud.yml`, `Dockerfile.edge-gpu`, `Dockerfile.jetson`, `docs/DEPLOYMENT.md` | — |
| Trịnh Quốc Trọng | Auto start/stop instance AWS và sửa cấu hình Edge GPU | ✅ Done | `edge_agent/src/app.py`, `requirements.txt` | — |
| Trịnh Quốc Trọng | Tích hợp end-to-end nhánh biển báo và polling trạng thái deploy | ✅ Done | `Layer1/perception.py`, `contracts.py` (PR #18) | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Đưa hệ thống lên mô hình edge–cloud trên AWS, có tự bật/tắt instance để tiết kiệm chi phí.

---

## 2026-08-25

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Cập nhật kiến trúc Layer 1 thế hệ mới với Traffic Light Head (H5) | ✅ Done | `docs/ARCHITECTURE.md` (+62 dòng) | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Bổ sung nhánh nhận diện đèn giao thông vào thiết kế Layer 1.

---

## 2026-08-26

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Thiết kế kiến trúc HydraNet và Head 2 (đèn giao thông) | ✅ Done | `training/models/hydranet.py`, `head2_traffic_light.py`, `ARCH_AND_TRAINING_SOLUTIONS.md`, `architecture_decisions.md` — 8 file, +771 | — |
| Trịnh Quốc Trọng | Công cụ chuẩn bị và kiểm tra dataset | ✅ Done | `tools/dataset_processor/prepare_dataset.py`, `visualize_dataset.py` | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Chốt kiến trúc multi-head dùng chung backbone và ghi lại lý do từng quyết định thiết kế.

---

## 2026-08-27

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Công cụ huấn luyện và inference HydraNet trên YOLOv12 | ✅ Done | `training/backbone_yolov12s/`, `head3_yolov12s/` — 31 file, +1.554 | — |
| Trịnh Quốc Trọng | Nhật ký huấn luyện AWS EC2 và phương pháp lược dữ liệu | ✅ Done | `training/AWS_EC2_TRAINING_LOG.md`; script lọc dữ liệu và config subset cho train trên AWS | — |
| Trịnh Quốc Trọng | Dọn thư mục Kaggle cũ và cập nhật `backbone_yolov12s` | ✅ Done | 18 file, +921/−498 | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Chuyển hướng huấn luyện sang EC2 và bắt đầu ghi nhật ký huấn luyện làm tài liệu tra cứu.

---

## 2026-08-28

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Chẩn đoán model biển báo từ `args.yaml` lượt train đầu | ✅ Done | Phát hiện pha `close_mosaic` **chưa từng chạy** (`epochs=100/close_mosaic=15`, early-stop ở ep28) và bẫy `optimizer=auto` bỏ qua `lr0` | — |
| Trịnh Quốc Trọng | Bổ sung tham số fine-tune cho `train.py` | ✅ Done | Thêm `--from-weights`, `--mosaic`, `--lr0`, `--cos-lr`, `--optimizer`; đổi mặc định `optimizer` từ `auto` sang `MuSGD` | — |
| Trịnh Quốc Trọng | Chạy pha tắt mosaic cho model biển báo (RTX 3060) | ✅ Done | `runs/signs_nomosaic` — 12 epoch, 1h35, `batch 6 @1280` (~8/12 GB VRAM) | 1.6h |
| Trịnh Quốc Trọng | Mở rộng nhật ký huấn luyện | ✅ Done | `AWS_EC2_TRAINING_LOG.md` — thêm mục C.5–C.8 (Tầng 1 hợp nhất, ByteTrack, OCR, Docker) và bài học D.12–D.17 | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Truy ra nguyên nhân hộp bao không khít của model biển báo và chạy pha sửa; hệ thống hoá các bài học đã rút vào nhật ký huấn luyện.

---

## 2026-08-29

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Đánh giá model biển báo sau pha tắt mosaic | ✅ Done | mAP50 **0.9436 → 0.9583**, mAP50-95 **0.7117 → 0.7394**, recall **0.880 → 0.922**; 25/27 class tăng. Weights `BEST_signs_vn27_nomosaic_ep8.pt` | — |
| Trịnh Quốc Trọng | Kiểm chứng trên dashcam thật `data/test/test_video3.mp4` | ✅ Done | Chạy 2 model × 5.402 frame @conf 0.6; loại được bắt nhầm nguy hiểm (ăng-ten ô tô → `height_limit`, lưng người đi xe máy → `no_left_turn`); độ liên tục **80,7% → 83,9%**. Video so sánh + highlight trong `outputs/` | — |
| Trịnh Quốc Trọng | Kết thúc và đánh giá `detection_yolo26s` v2 trên EC2 | ✅ Done | mAP50 **0.6402 → 0.6633**, mAP50-95 **0.3361 → 0.3539**, cả 7 class đều tăng. Weights `BEST_detection_bdd20k_v2_ep12.pt` | — |
| Trịnh Quốc Trọng | Thử pha tắt mosaic cho `detection_yolo26s` v2 | ⛔ Dừng sớm | Kết quả **âm** (−0,76 mAP50-95, giảm đơn điệu 5 epoch) → dừng ở ep5/12 theo tiêu chí đặt trước khi chạy. Giữ nguyên `best.pt` cũ | 2.5h |
| Trịnh Quốc Trọng | Sao lưu toàn bộ artifact từ EC2 trước khi dừng máy | ✅ Done | 380 MB về repo (`runs_ec2/`, logs, dataset manifest), `best.pt` đối chiếu **md5 khớp** | — |
| Trịnh Quốc Trọng | Cập nhật tài liệu kỹ thuật | ✅ Done | `AWS_EC2_TRAINING_LOG.md` **66 → 1.018 dòng** (so với bản commit 27/08), thêm bài học D.18–D.19; `LAYER1_MODEL_PLAN.md` (592 dòng); `detection_yolo26s/TRAINING_REPORT.md` | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Hai model Layer 1 chính đều lên số đo mới và đã kiểm chứng trên dashcam thật, không chỉ trên tập val.
- **Trịnh Quốc Trọng:** Ba giả thuyết kỹ thuật bị chính phép đo bác bỏ (`imgsz` cứu vật nhỏ, P2/4 cho biển tam giác, tắt mosaic cho detection) — đều đã ghi lại thành bài học D.18 thay vì bỏ qua.

---
