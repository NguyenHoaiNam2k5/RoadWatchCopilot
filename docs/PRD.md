# Product Requirements Document (PRD)

*Dự án: RoadWatch Copilot — Trợ lý cảnh báo hỗ trợ lái đa phương thức trên edge*

## 1. Tầm nhìn và phạm vi

RoadWatch Copilot là một lớp hỗ trợ nhận thức cho camera trước ô tô, ưu tiên bối
cảnh giao thông hỗn hợp tại Việt Nam. Hệ thống nhận diện tác nhân, làn đường,
biển báo và xu hướng nguy hiểm, sau đó phát cảnh báo ngắn bằng HUD, beep và
Piper TTS tiếng Việt.

RoadWatch **không phải hệ thống tự lái**. Sản phẩm không tự phanh, không đánh lái,
không điều khiển ga và không ra actuator command.

## 2. Người dùng và user stories

### Driver

- Muốn biết mối nguy nào đang ở trước, bên trái hoặc bên phải mà không phải nhìn
  lâu vào màn hình.
- Muốn cảnh báo critical phát ngay, còn traffic đông nhưng an toàn không bị đọc
  TTS liên tục.
- Muốn có thể pause, seek và đổi video khi demo mà không rò trạng thái phiên cũ.

### Engineer ADAS

- Muốn xem bounding box, lane/drivable-area, biển báo, event history, TTS
  lifecycle, traffic context và latency.
- Muốn xem evidence packet và cấu hình ngưỡng trong HITL mà không làm thay đổi
  critical decision ngoài ý muốn.
- Muốn replay cùng một video/timestamp để tái lập false positive hoặc missed event.

## 3. Chức năng sản phẩm

1. **Perception:** object detection cho person, bicycle, motorcycle, car, bus,
   truck; traffic-sign detection; lane và drivable-area inference.
2. **Tracking và motion:** track ID, lateral motion, image-space closing trend,
   path conflict và temporal confirmation.
3. **Risk events:** FCW, VRU, cut-in, cross-traffic, lead-braking proxy và LDW.
4. **Traffic Context v1:** nhận biết `normal`/`dense`, đếm track đã xác nhận,
   lọc người trên vỉa hè và chuyển event rủi ro thấp sang HUD-only.
5. **Traffic sign:** temporal confirmation, lane relevance, speed arbitration,
   orientation gate cho No Entry và ưu tiên một cảnh báo khi nhiều biển cùng frame.
6. **Alert Governor:** severity, debounce, cooldown, deduplication và critical
   preemption.
7. **Audio:** single-owner browser/server, context beep, Piper
   `vi_VN-vais1000-medium` offline; banner và TTS dùng cùng canonical message.
8. **UI:** Driver HUD tối giản và Engineer Dashboard có event history, metrics,
   evidence packets, HITL và playback controls.
9. **Deployment:** chạy local Windows/AMD, cloud evaluation, AAOS emulator và
   hướng đóng gói edge ARM64/Jetson.

## 4. Mục tiêu đo lường

| Nhóm | Mục tiêu release đề xuất | Ghi chú |
|---|---:|---|
| Critical FCW/VRU event recall | >= 0.95 trên locked/closed-course set | Không suy diễn cho mọi video không nhãn |
| Critical false alert | <= 0.1/phút | Đo theo event, không chỉ theo box |
| All-alert false positive | <= 1/phút | Tách dense và normal |
| Lane count accuracy | >= 0.95 | Báo cáo theo day/night/rain/multi-lane |
| E2E P95 | <= 150 ms cho edge target đã định danh | Cloud replay không phải edge proof |
| Demo display FPS | >= 20 FPS | Jetson >= 30 FPS chỉ sau benchmark thật |
| Audio overlap | 0 | Một event chỉ có một audio owner |
| Banner/TTS equality | 100% | So sánh canonical payload |

## 5. Ranh giới kỹ thuật

- Camera hiện tại là video replay; chưa có camera VinFast, CAN, radar, GPS hoặc
  calibration được OEM xác nhận.
- TTC và khoảng cách khi chưa calibration chỉ là image-space proxy và phải gắn
  `estimated`/`uncalibrated`.
- AAOS hiện mô phỏng HMI/vehicle contract; không tuyên bố đã truy cập VinFast API.
- SLM chỉ giải thích event bất đồng bộ; không được tạo, sửa, suppress hoặc
  escalate cảnh báo critical.

## 6. Milestones

1. **MVP:** replay video → perception → risk → alert → TTS/HUD → dashboard.
2. **Phase 2:** Traffic Context, playback isolation, sign arbitration, model
   promotion và evidence reproducibility.
3. **Edge readiness:** ONNX/TensorRT/INT8 benchmark trên hardware thật, AAOS
   integration contract và closed-course validation.
4. **Production exploration:** fleet telemetry, OTA model governance và OEM
   integration review; chỉ thực hiện khi có đối tác/hardware/API phù hợp.
