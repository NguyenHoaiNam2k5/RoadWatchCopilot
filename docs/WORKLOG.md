
# Worklog — Team RoadWatch Copilot

> Ghi lại tất cả công việc đã làm theo ngày. Ai làm gì, kết quả gì.

---

## 2026-08-02

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Khởi tạo bộ tài liệu nền của dự án | ✅ Done | `PRD.md`, `PROJECT_BRIEF.md`, `ARCHITECTURE.md`, `CONTRIBUTING.md`, `WORKLOG.md`, README các module | — |
| Trịnh Quốc Trọng | Lập kế hoạch dự án và quy ước làm việc | ✅ Done | `PROJECT_PLAN.md` (OKR, Data Strategy, MLOps release tactics, LDW); `docker-compose.yml`, `edge_agent/Dockerfile`, quy ước commit có đánh version | — |
| Lê Kim Nam | Chốt bài toán RoadWatch Copilot, giao thông hỗn hợp Việt Nam và guardrails chỉ cảnh báo | ✅ Done | Context sản phẩm, user stories và safety boundary | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Dựng nền tài liệu và quy ước cho cả nhóm — kiến trúc, PRD, kế hoạch và luật commit.
- **Lê Kim Nam:** Chốt phạm vi sản phẩm, nhu cầu tài xế Việt Nam và nguyên tắc không tự lái.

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
| Lê Kim Nam | Phân tích app native hay web và thống nhất các mặt phẳng local web, Driver HUD, Engineer Dashboard, AAOS | ✅ Done | Kiến trúc dual-plane và hướng demo offline | — |

**Tổng kết ngày:**

- **Nguyễn Hoài Nam:** Khởi tạo module Monocular Depth và demo video đầu tiên.
- **Đỗ Trung Kiên:** Đã xác định được lane detection và các khái niệm nền tảng cần học. Chuẩn bị chạy pipeline UFLDv2 trên video thực tế.
- **Lê Kim Nam:** Chọn web local làm evaluation plane, đồng thời giữ AAOS simulation cho khả năng triển khai thực tế.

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
| Lê Kim Nam | Kiểm kê YOLO11n, traffic-sign detector, YOLOP, phần cứng thiết bị Windows, media và model | ✅ Done | Model inventory, asset policy và runtime assumptions | — |

**Tổng kết ngày:**

- **Nguyễn Hoài Nam:** Hoàn thiện pipeline inference và evaluation nghiêm ngặt theo KITTI.
- **Đỗ Trung Kiên:** Đã có thêm kết quả từ CLRNet/CLRKDNet và UFLDv2 self-export để đối chiếu. Model UFLDv2 cho cảm giác tốt hơn, với tốc độ nhanh hơn.
- **Trịnh Quốc Trọng:** Chuẩn hoá quy tắc đóng gói Docker cho toàn bộ module training.
- **Lê Kim Nam:** Xác nhận các model/asset hiện có và giới hạn triển khai trên laptop AMD, edge và cloud.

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
| Lê Kim Nam | Chốt kiến trúc pipeline E2E RoadWatch và ranh giới cảnh báo an toàn | ✅ Done | Perception → tracking → risk → alert → TTS/UI; không có actuator command | 1h |
| Lê Kim Nam | Thiết lập tiêu chí Quality Gate, fallback và bằng chứng nghiệm thu cho MVP | ✅ Done | Master Action Plan, metric baseline và release-gate workflow | 0.5h |
| Nguyễn Hoài Nam | Tối ưu pipeline video và đo FPS          | ✅ Done | Fast processor, input `518×294`/`448×252`, model FPS và pipeline FPS | 1h   |
| Nguyễn Hoài Nam | Xuất ONNX FP16 và chạy ONNX Runtime CUDA | ✅ Done | Luồng deployment riêng, kiểm tra `CUDAExecutionProvider`             | 1h   |
| Nguyễn Hoài Nam | Đánh giá chất lượng ONNX FP16            | ✅ Done | Phân tích ảnh hưởng của resize và FP16 đến accuracy                  | 1h   |
| Trịnh Quốc Trọng | Hoàn tất và merge pipeline YOLOPv2 Docker inference (trùng hai dòng *Agent* ở trên) | ✅ Done | [`training/module_yolopv2`](https://github.com/AI20K-Build-Phase-Cohort-3/P-162/tree/main/training/module_yolopv2) — `demo.py`, `evaluate.py`, `Dockerfile`, script setup/run/eval, `test_pipeline.py`, mock BDD100k · PR #1 | — |
| Lê Kim Nam | Hoàn thiện roadmap các giai đoạn, quality gate, fallback và bằng chứng nghiệm thu | ✅ Done | Master Action Plan và release-gate workflow | — |

**Tổng kết ngày:**

- **Nguyễn Hoài Nam:** Hoàn thiện pipeline chạy inference YOLOPv2 bằng Docker, tối ưu luồng video và thử nghiệm deployment ONNX FP16.
- **Trịnh Quốc Trọng:** Chốt và merge pipeline YOLOPv2 Docker kèm đường đánh giá và test (PR #1).
- **Lê Kim Nam:** Thống nhất cách triển khai theo từng gate, luôn có bằng chứng và đường rollback.
- **Lê Kim Nam:** Định hình luồng sản phẩm có thể replay bằng video, đo được và rollback an toàn trước khi mở rộng model.

---

## 2026-08-09

| Member          | Task                                 | Status  | Output                                                                                           | Time |
| --------------- | ------------------------------------ | ------- | ------------------------------------------------------------------------------------------------ | ---- |
| Nguyễn Hoài Nam | Docker hóa monocular depth inference | ✅ Done | [`training/module_monocular_depth`](https://github.com/AI20K-Build-Phase-Cohort-3/P-162/tree/main/training/module_monocular_depth) hỗ trợ CPU/GPU | 1h   |
| Đỗ Trung Kiên | Phân tích kiến trúc bốn tầng mới của RoadWatch Copilot | ✅ Done | Chuẩn bị cho công việc ở tầng 4 (SLM) | 2.5h |
| Trịnh Quốc Trọng | Hợp nhất tài liệu kiến trúc 4 tầng và sơ đồ | ✅ Done | `docs/ARCHITECTURE.md` + README các module; gỡ `PROJECT_PLAN.md` không dùng (PR #2, #3, #4) | — |
| Trịnh Quốc Trọng | Bộ sinh mock data theo kịch bản cho Layer 1–3 | ✅ Done | [`tools/mock_generator/`](https://github.com/AI20K-Build-Phase-Cohort-3/P-162/tree/main/tools/mock_generator) — 3 generator + test, kịch bản 5s chuẩn; sửa lỗi làm tròn TTC (PR #5, #6) | — |
| Trịnh Quốc Trọng | Data Contract bằng Pydantic cho Layer 1→3 và script đánh giá BDD100K | ✅ Done | `edge_agent/src/contracts.py`; bổ sung metric detector trong `evaluate.py` | — |

**Tổng kết ngày:**

- **Nguyễn Hoài Nam:** Hoàn thiện module Docker inference, evaluation và cấu hình GPU.
- **Đỗ Trung Kiên:** Xác định hướng thực hiện tiếp theo cho tầng SLM chạy offline.
- **Trịnh Quốc Trọng:** Khoá giao diện dữ liệu giữa các tầng bằng Pydantic contract, và có mock data để phát triển tầng 2–3 song song khi tầng 1 chưa xong.

---

## 2026-08-10

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Lê Kim Nam | Xây dựng và kiểm thử pipeline perception → tracking → risk → alert → TTS → UI | ✅ Done | MVP end-to-end chạy được với video replay | — |

**Tổng kết ngày:**

- **Lê Kim Nam:** Hoàn thiện luồng E2E đầu tiên để phân tích video, sinh cảnh báo và hiển thị cho tài xế/kỹ sư.

---

## 2026-08-11

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Lê Kim Nam | Xây dựng Frame Replay, Event Gate và Prompt Generator cho luồng giải thích | ✅ Done | Replay theo frame, kiểm soát event và 24 test Phase 1; regression 27/27 pass | 0.5h |
| Đỗ Trung Kiên | Tích hợp SLM bất đồng bộ với cancel semantics, Output Guard và deterministic fallback | ✅ Done | SLM không chặn critical path; smoke test opt-in và fallback khi thiếu model | 0.75h |
| Nguyễn Hoài Nam | Tích hợp Piper TTS, Audio Arbiter, interrupt và mute watcher | ✅ Done | TTS offline, ưu tiên cảnh báo critical và manual audio scripts | 0.75h |
| Lê Kim Nam | Hợp nhất Orchestrator, CLI, E2E race tests và Docker CPU local | ✅ Done | Luồng E2E offline/manual acceptance và kiểm soát cạnh tranh SLM/TTS | 1h |

**Tổng kết ngày:**

- **Lê Kim Nam:** Hoàn thành pipeline frame-to-event nền tảng; mock 150 frame tạo đúng một P2 alert và một critical transition mà không cần SLM/TTS/model.
- **Đỗ Trung Kiên:** Hoàn thành backend SLM/TTS phía sau protocol, có test deterministic và smoke/manual path không tự tải artifact.
- **Nguyễn Hoài Nam:** Hoàn thiện Layer 4 end-to-end; critical path có thể hủy SLM/TTS, dừng voice và mount model/voice ngoài Git.

---

## 2026-08-12

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Kaggle inference cho YOLOPv2 và trích xuất lane line ra JSON | ✅ Done | `module_yolopv2/kaggle_inference.py`, `run_kaggle.sh`, `demo.py` | — |
| Trịnh Quốc Trọng | Pinhole Model ước lượng `depth_z` kèm test | ✅ Done | `training/module_yolopv2/test_pinhole.py` — Test Case 1 | — |
| Lê Kim Nam | Chuẩn hóa logic cảnh báo FCW, VRU, cut-in, cross-traffic và LDW trên dữ liệu video replay | ✅ Done | Rule engine có temporal confirmation, hướng trái/phải và safety disclaimer | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Bổ sung ước lượng khoảng cách bằng pinhole model cho nhánh YOLOPv2.
- **Lê Kim Nam:** Đặt tiêu chí cảnh báo theo nguy cơ ảnh hưởng ego vehicle thay vì chỉ dựa trên việc có bounding box.

---

## 2026-08-14

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Lê Kim Nam | Chuẩn bị fine-tune object/lane trên Kaggle, preflight GPU, taxonomy và human quality gate | ✅ Done | Quy trình Kaggle không train trực tiếp trên laptop AMD | — |

**Tổng kết ngày:**

- **Lê Kim Nam:** Xác lập pipeline huấn luyện từ xa an toàn, có pilot, quality gate và không làm ảnh hưởng baseline production.

---

## 2026-08-15

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Hoàn thiện pipeline Layer 1 perception và web demo UI | ✅ Done | `edge_agent/src/Layer1/perception.py`, `scripts/run_layer1.py`, vendor YOLOPv2 — 102 file, +6.169/−2.012 | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Layer 1 chạy end-to-end và có giao diện demo trên web.

---

## 2026-08-16

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Lê Kim Nam | Xử lý các phiên Kaggle, BDD100K/DAWN pass gate và cách ly BARD | ✅ Done | Dataset manifest, pilot/full-training checkpoints | — |

**Tổng kết ngày:**

- **Lê Kim Nam:** Hoàn thiện cách kiểm soát dataset, credential và checkpoint trong quá trình fine-tune từ xa.

---

## 2026-08-17

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Containerize frontend/backend và tích hợp telemetry Layer 4 | ✅ Done | `Dockerfile.backend`, `docker-compose.yml`, `pipeline_async.py`, thêm `httpx` — 40 file | — |
| Trịnh Quốc Trọng | Tách web-backend riêng để proxy websocket | ✅ Done | `web_demo/app.py`; xử lý xung đột cổng | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Đóng gói toàn bộ demo bằng Docker và tách lớp proxy websocket khỏi backend chính.

---

## 2026-08-18

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Lê Kim Nam | Review model object/lane, traffic-sign metrics và replay các video thực tế | ✅ Done | Baseline/candidate comparison; không promote chỉ vì mAP | — |

**Tổng kết ngày:**

- **Lê Kim Nam:** Chuyển tiêu chí đánh giá từ metric tĩnh sang event recall, false alert, latency và bằng chứng replay.

---

## 2026-08-20

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Lê Kim Nam | Tích hợp traffic-sign alerting, canonical banner/TTS, speed arbitration và No Entry orientation | ✅ Done | Sign event có temporal/lane relevance gate | — |

**Tổng kết ngày:**

- **Lê Kim Nam:** Đồng bộ nội dung banner và TTS, giảm cảnh báo biển báo sai hướng hoặc chỉ xuất hiện ở một frame.

---

## 2026-08-22

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Lê Kim Nam | A/B benchmark VieNeu và Piper; khóa Piper `vi_VN-vais1000-medium` làm release baseline | ✅ Done | TTS provider interface, fallback và audio quality gate | — |

**Tổng kết ngày:**

- **Lê Kim Nam:** Giữ Piper làm baseline offline có thể rollback, không promote candidate TTS khi chưa qua human listening gate.

---

## 2026-08-24

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Dựng triển khai phân tán AWS (edge + cloud) | ✅ Done | `docker-compose.edge.yml`, `docker-compose.cloud.yml`, `Dockerfile.edge-gpu`, `Dockerfile.jetson`, `docs/DEPLOYMENT.md` | — |
| Trịnh Quốc Trọng | Auto start/stop instance AWS và sửa cấu hình Edge GPU | ✅ Done | `edge_agent/src/app.py`, `requirements.txt` | — |
| Trịnh Quốc Trọng | Tích hợp end-to-end nhánh biển báo và polling trạng thái deploy | ✅ Done | `Layer1/perception.py`, `contracts.py` (PR #18) | — |
| Lê Kim Nam | Tích hợp SLM explanation bất đồng bộ, queue/fallback và hiển thị Engineer Console | ✅ Done | SLM không nằm trong critical path, thiếu asset thì deterministic fallback | — |
| Nguyễn Hoài Nam | Kiểm tra và hoàn thiện TTS | ✅ Done | Rà soát luồng tổng hợp/phát giọng nói, xử lý các lỗi ảnh hưởng đến cảnh báo âm thanh và hoàn thiện trải nghiệm TTS tiếng Việt | — |
| Đỗ Trung Kiên | Nghiên cứu product positioning và biên tập deck RoadWatch | ✅ Done | Rà narrative giải pháp/hệ thống/giá trị, rà claim cạnh tranh–thị trường theo evidence; tạo phương án trực quan cho slide tính năng và thị trường, tránh diễn giải quá mức về AAOS/OEM camera | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Đưa hệ thống lên mô hình edge–cloud trên AWS, có tự bật/tắt instance để tiết kiệm chi phí.
- **Lê Kim Nam:** Giới hạn SLM ở vai trò giải thích và bảo đảm hệ thống vẫn hoạt động khi SLM không khả dụng.
- **Nguyễn Hoài Nam:** Kiểm tra và hoàn thiện luồng TTS để cảnh báo âm thanh hoạt động ổn định, rõ ràng hơn.
- **Đỗ Trung Kiên:** Chuẩn hóa cách kể câu chuyện sản phẩm từ kỹ thuật sang giá trị, đồng thời giữ rõ giới hạn evidence và khả năng tương thích triển khai.

---

## 2026-08-25

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Cập nhật kiến trúc Layer 1 thế hệ mới với Traffic Light Head (H5) | ✅ Done | `docs/ARCHITECTURE.md` (+62 dòng) | — |
| Lê Kim Nam | Xử lý seek/pause/video switch, audio dedupe, single owner và service-worker cache | ✅ Done | Session isolation, audio overlap prevention và UI v4 | — |
| Đỗ Trung Kiên | Khảo sát `training/roadwatch_v2` và đường chạy có quan sát | ✅ Done | So sánh với RoadWatch trước đó, rà hướng local/EC2, asset và trace/metric cần quan sát để bắt lỗi runtime trước khi thay đổi logic | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Bổ sung nhánh nhận diện đèn giao thông vào thiết kế Layer 1.
- **Lê Kim Nam:** Giải quyết lỗi giữ nhầm video/audio giữa các session và ngăn phát TTS trùng.
- **Đỗ Trung Kiên:** Xác định baseline cần đo và khả năng observability trước khi tối ưu/integrate model.

---

## 2026-08-26

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Thiết kế kiến trúc HydraNet và Head 2 (đèn giao thông) | ✅ Done | `training/models/hydranet.py`, `head2_traffic_light.py`, `ARCH_AND_TRAINING_SOLUTIONS.md`, `architecture_decisions.md` — 8 file, +771 | — |
| Trịnh Quốc Trọng | Công cụ chuẩn bị và kiểm tra dataset | ✅ Done | `tools/dataset_processor/prepare_dataset.py`, `visualize_dataset.py` | — |
| Lê Kim Nam | Tối ưu streaming/display FPS, chỉnh Driver HUD/Engineer layout và playback UX | ✅ Done | Video giữ aspect ratio; metric và event history rõ hơn | — |
| Nguyễn Hoài Nam | Kiểm tra và hoàn thiện algorithm | ✅ Done | Rà soát luồng perception, tracking, risk và event; hiệu chỉnh các trường hợp biên để thuật toán hoạt động ổn định hơn | — |
| Đỗ Trung Kiên | Triển khai/đánh giá baseline `roadwatch_v2` trên EC2 GPU | ✅ Done | Chuẩn bị model/video, kiểm tra model object–lane–sign; lần theo chênh lệch UI p95 và E2E latency, frame sampling, polling/buffer và ảnh hưởng upload video | — |
| Đỗ Trung Kiên | Nghiên cứu phương án perception và streaming | ✅ Done | Đánh giá YOLOPv2 so với detector riêng, vai trò lane mask/line và phương án giữ phân tách model để có thể so sánh chất lượng–độ trễ | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Chốt kiến trúc multi-head dùng chung backbone và ghi lại lý do từng quyết định thiết kế.
- **Lê Kim Nam:** Chuẩn hóa UI theo màn hình xe, tách Driver HUD/Engineer Console và bảo toàn tỷ lệ video.
- **Nguyễn Hoài Nam:** Kiểm tra và hoàn thiện thuật toán, cải thiện tính ổn định của luồng phát hiện và cảnh báo.
- **Đỗ Trung Kiên:** Làm rõ phạm vi latency thực đo và các trade-off giữa chất lượng perception, sampling và streaming trước khi chọn hướng tối ưu.

---

## 2026-08-27

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Công cụ huấn luyện và inference HydraNet trên YOLOv12 | ✅ Done | `training/backbone_yolov12s/`, `head3_yolov12s/` — 31 file, +1.554 | — |
| Trịnh Quốc Trọng | Nhật ký huấn luyện AWS EC2 và phương pháp lược dữ liệu | ✅ Done | `training/AWS_EC2_TRAINING_LOG.md`; script lọc dữ liệu và config subset cho train trên AWS | — |
| Trịnh Quốc Trọng | Dọn thư mục Kaggle cũ và cập nhật `backbone_yolov12s` | ✅ Done | 18 file, +921/−498 | — |
| Lê Kim Nam | Thiết kế và tích hợp Traffic Context v1: dense mode, selective audio, context beep | ✅ Done | Dense traffic an toàn giảm audio; critical vẫn preempt | — |
| Đỗ Trung Kiên | Thiết kế phạm vi SLM và quality gate cho RoadWatch | ✅ Done | Phân tích use case có ích so với rule/template, chốt SLM chỉ tạo giải thích sau event; xác định payload evidence, prompt theo event, validator/fallback và yêu cầu chạy bất đồng bộ | — |
| Đỗ Trung Kiên | Nghiên cứu runtime SLM edge và kế hoạch benchmark | ✅ Done | So sánh CPU/GPU ONNX, Qwen 0.5B/1.7B quantized, TensorRT/TensorRT-LLM; chọn hướng ONNX GPU cùng runtime, benchmark độc lập trước khi tích hợp E2E | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Chuyển hướng huấn luyện sang EC2 và bắt đầu ghi nhật ký huấn luyện làm tài liệu tra cứu.
- **Lê Kim Nam:** Giảm cảnh báo quá tải trong giao thông đông bằng context engine, selective audio và hysteresis.
- **Đỗ Trung Kiên:** Chuyển mục tiêu SLM từ “nói cảnh báo tự nhiên” sang diễn giải có evidence cho kỹ sư, không tranh quyền với rule engine/TTS safety path.

---

## 2026-08-28

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Trịnh Quốc Trọng | Chẩn đoán model biển báo từ `args.yaml` lượt train đầu | ✅ Done | Phát hiện pha `close_mosaic` **chưa từng chạy** (`epochs=100/close_mosaic=15`, early-stop ở ep28) và bẫy `optimizer=auto` bỏ qua `lr0` | — |
| Trịnh Quốc Trọng | Bổ sung tham số fine-tune cho `train.py` | ✅ Done | Thêm `--from-weights`, `--mosaic`, `--lr0`, `--cos-lr`, `--optimizer`; đổi mặc định `optimizer` từ `auto` sang `MuSGD` | — |
| Trịnh Quốc Trọng | Chạy pha tắt mosaic cho model biển báo (RTX 3060) | ✅ Done | `runs/signs_nomosaic` — 12 epoch, 1h35, `batch 6 @1280` (~8/12 GB VRAM) | 1.6h |
| Trịnh Quốc Trọng | Mở rộng nhật ký huấn luyện | ✅ Done | `AWS_EC2_TRAINING_LOG.md` — thêm mục C.5–C.8 (Tầng 1 hợp nhất, ByteTrack, OCR, Docker) và bài học D.12–D.17 | — |
| Lê Kim Nam | Hoàn thiện TTS duplicate fix, Piper fingerprint, canonical message và fallback provider | ✅ Done | Không dùng browser voice ngẫu nhiên; WAV có namespace/hash | — |
| Đỗ Trung Kiên | Rà dữ liệu đầu vào, prompt và tiêu chí valid cho FCW | ✅ Done | Dùng metadata risk/tracking thực tế thay vì text tự do; thử one-shot, JSON compact, một câu tiếng Việt có nguyên nhân/evidence/ngưỡng và guardrail chống hallucination | — |
| Đỗ Trung Kiên | Tích hợp diễn giải SLM ONNX bất đồng bộ và chuẩn hóa asset | ✅ Done | Prompt/validator theo event, worker FIFO có fallback ngoài critical path; ghi package Qwen2.5-0.5B ONNX Q4F16, checksum và Drive distribution. Commit `1bb4b4d`, `5933716`, `755e46f` | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Truy ra nguyên nhân hộp bao không khít của model biển báo và chạy pha sửa; hệ thống hoá các bài học đã rút vào nhật ký huấn luyện.
- **Lê Kim Nam:** Khóa audio owner và model Piper chính thức để banner, TTS và cache dùng cùng một nguồn sự thật.
- **Đỗ Trung Kiên:** Khóa cấu trúc đầu vào/đầu ra có thể validate trước khi biến SLM thành extension của pipeline.
- **Đỗ Trung Kiên:** Đưa SLM vào vai trò diễn giải có validator/fallback, không để model ngôn ngữ chặn cảnh báo deterministic.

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
| Lê Kim Nam | Kiểm tra model candidate, lane candidate, cloud/AAOS feasibility và tài liệu doanh nghiệp | ✅ Done | Phân biệt Active/Candidate/Blocked, không claim Jetson/VinFast khi chưa có bằng chứng | — |
| Đỗ Trung Kiên | Tối ưu đường benchmark ONNX CUDA ARM64 | ✅ Done | Chẩn đoán giới hạn RAM khi build ONNX Runtime trên `g5g.xlarge`, kiểm soát parallelism/swap và xác minh CUDA provider trước khi đo Qwen 0.5B/1.7B | — |
| Đỗ Trung Kiên | Xây benchmark ONNX SLM tái lập được cho 8 event | ✅ Done | Dùng cùng prompt/validator runtime; baseline CUDA ARM64 Qwen2.5-0.5B Q4F16 đạt 99/99 output hợp lệ trong phạm vi benchmark độc lập. Commit `442562d`; script/report tại `eval/slm_onnx_benchmark/` | — |

**Tổng kết ngày:**

- **Trịnh Quốc Trọng:** Hai model Layer 1 chính đều lên số đo mới và đã kiểm chứng trên dashcam thật, không chỉ trên tập val.
- **Trịnh Quốc Trọng:** Ba giả thuyết kỹ thuật bị chính phép đo bác bỏ (`imgsz` cứu vật nhỏ, P2/4 cho biển tam giác, tắt mosaic cho detection) — đều đã ghi lại thành bài học D.18 thay vì bỏ qua.
- **Lê Kim Nam:** Đánh giá ứng viên theo event-level evidence và giữ rõ ranh giới giữa demo replay, edge target và tích hợp xe thật.
- **Đỗ Trung Kiên:** Hoàn tất lựa chọn Qwen 0.5B theo quality/latency benchmark và tách rõ latency sinh ngôn ngữ khỏi metric E2E.
- **Đỗ Trung Kiên:** Có baseline chất lượng/latency cho đường diễn giải SLM; số đo không được dùng thay cho latency E2E của RoadWatch.

---

## 2026-08-30

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Lê Kim Nam | Hợp nhất landing page P-162 với RoadWatch Copilot, chuẩn hóa README, Drive asset bootstrap và package release | ✅ Done | `roadwatch_copilot` có local/GCP/AAOS documentation và asset không commit | — |
| Đỗ Trung Kiên | Kiểm thử release `main` mới trên EC2 và so sánh hai source tree | ✅ Done | Port phần SLM đã kiểm chứng sang base mới, chạy replay end-to-end; phân tích sự khác nhau của FPS cap và phạm vi đo E2E trước khi chọn release chuẩn | — |
| Đỗ Trung Kiên | Port SLM CUDA theo `web_demo` base mới và hiệu chỉnh evidence | ✅ Done | Đưa SLM ONNX CUDA lên base mới, sửa payload diễn giải cut-in và chuyển speed classifier sang ONNX CUDA. Commit `2a0bf28`, `2143e1b`, `bd1aefd` | — |
| Đỗ Trung Kiên | Thiết kế Cloud Run gateway cho demo đa driver | ✅ Done | Chốt Cloud Run chỉ serve React/gateway, route theo credential driver tới EC2 GPU stateful; giới hạn upload và không đưa model/video/inference vào GCP | — |

**Tổng kết ngày:**

- **Lê Kim Nam:** Chuẩn hóa package RoadWatch để người khác có thể clone, tải asset và chạy đúng luồng E2E.
- **Đỗ Trung Kiên:** Xác nhận release EC2 mới bằng replay/metric rồi mới tách public UI/gateway khỏi inference GPU.
- **Đỗ Trung Kiên:** Đồng bộ đường SLM/perception CUDA với base mới thay vì giữ implementation cũ tách rời.

---

## 2026-08-31

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Lê Kim Nam | Chốt UI/UX mockup, bảo đảm video không méo, kiểm tra performance và fallback | ✅ Done | Driver/Engineer HUD thống nhất, có evidence QA | — |
| Đỗ Trung Kiên | Hoàn thiện và kiểm thử demo Cloud Run → EC2 theo driver | ✅ Done | Sửa frontend/gateway, TTS và upload; tạo Driver 2 từ template, route độc lập với Driver 1, kiểm tra session isolation và vận hành start/stop instance | — |
| Đỗ Trung Kiên | Chốt checkpoint deploy demo EC2/GCP | ✅ Done | Luồng browser → Cloud Run gateway → EC2 GPU stateful theo driver; model và inference chỉ nằm trên EC2. Commit `93c16e2` | — |
| Đỗ Trung Kiên | Rà chất lượng cảnh báo và nội dung trình bày kỹ thuật | ✅ Done | Kiểm tra replay/time window các event lane/FCW, đánh giá hoán đổi detector YOLO11n–YOLOP; đồng thời xây phương án slide market/kiến trúc và báo cáo tài nguyên | — |

**Tổng kết ngày:**

- **Lê Kim Nam:** Hoàn thiện trải nghiệm Driver/Engineer theo bố cục màn hình xe và giữ an toàn khi hiệu năng suy giảm.
- **Đỗ Trung Kiên:** Chứng minh được demo đa driver từ public gateway tới EC2 riêng, đồng thời ghi nhận các vấn đề perception/LDW cần tiếp tục hiệu chỉnh bằng replay evidence.
- **Đỗ Trung Kiên:** Ghi lại checkpoint để tái lập đường demo EC2/GCP, tách gateway public khỏi inference GPU.

---

## 2026-09-01

| Member | Task | Status | Output | Time |
| ------ | ---- | ------ | ------ | ---- |
| Lê Kim Nam | Snapshot toàn bộ P-162/main/docs và tái cấu trúc tài liệu theo RoadWatch | ✅ Done | 57 file gốc được sao chép; core docs/guide được contextualize trong `phase2/docs` | — |
| Đỗ Trung Kiên | Đánh giá kỹ thuật end-to-end và trực quan hóa KPI tài nguyên | ✅ Done | Đo processed FPS, p95 latency, CPU/RAM/GPU/VRAM trên `test_video1.mp4`; tạo các phương án slide KPI để trình bày mức sử dụng tài nguyên thay vì chỉ báo cáo text | — |
| Đỗ Trung Kiên | Hòa giải nhánh demo EC2/GCP vào `main` | ✅ Done | Resolve có chọn lọc để giữ landing/router `main` cùng dashboard, gateway, driver routing và SLM; kiểm tra build/test trước khi merge để người khác vẫn clone/chạy local được | — |

**Tổng kết ngày:**

- **Lê Kim Nam:** Hoàn tất bộ tài liệu phase 2 có thể đối chiếu, giới thiệu, phát triển tiếp và fallback về source commit.
- **Nguyễn Hoài Nam:** Hoàn thiện video demo phục vụ đánh giá và trình bày sản phẩm RoadWatch.
- **Đỗ Trung Kiên:** Đưa demo EC2/GCP và evidence hiệu năng về `main`, đồng thời giữ ranh giới chạy local, Cloud Run gateway và inference GPU.
