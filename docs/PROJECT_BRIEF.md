# RoadWatch Copilot — Project Brief

## 1. Tóm tắt dự án

**RoadWatch Copilot** là trợ lý ADAS chạy trên camera trước, được thiết kế cho
giao thông hỗn hợp Việt Nam. Thay vì phát beep cứng nhắc cho mọi object, hệ thống
theo dõi tác nhân, ước lượng xung đột đường đi, phân cấp rủi ro và phát cảnh báo
tiếng Việt ngắn gọn, có hướng và hành động.

Bản demo hiện tại dùng video làm camera input. Khi triển khai thật, video input
được thay bằng camera pipeline trên edge; contract perception/risk/alert không đổi.

## 2. Bài toán

- Nhiều xe máy, người đi bộ và phương tiện lớn cùng xuất hiện trong một frame.
- Một object ở gần chưa chắc là nguy hiểm; cảnh báo theo box đơn lẻ tạo alert fatigue.
- Tài xế cần biết đối tượng nào, ở đâu, đang làm gì và cần phản ứng thế nào.
- Cloud-only inference có thể tạo độ trễ và mất hoạt động khi mạng không ổn định.

## 3. Giải pháp

```text
Video/Camera
  → Object + Sign + Lane Perception
  → Tracking + Motion/Path Conflict
  → Risk Engine
  → Traffic Context + Alert Governor
  → HUD / Beep / Piper Vietnamese TTS
```

Điểm khác biệt của RoadWatch là **context-aware alerting**: trong dense traffic,
event an toàn được lưu cho Engineer và hiển thị HUD nhưng không liên tục chiếm
audio channel; nguy cơ thật sự ảnh hưởng ego path vẫn được ưu tiên.

## 4. Tech stack hiện tại

| Layer | Công nghệ | Vai trò |
|---|---|---|
| Perception | YOLO11/ONNX, traffic-sign detector, YOLOP/TwinLiteNet candidate | Box, sign, lane/drivable area |
| Tracking | ByteTrack-style temporal association | Ổn định track và tránh đếm duplicate |
| Risk | Python deterministic rules, image-space kinematics | FCW/VRU/cut-in/cross-traffic/LDW |
| Alert | AlertGovernor + Traffic Context v1 | Severity, dedupe, cooldown, routing |
| Audio | Piper `vi_VN-vais1000-medium`, browser/server single owner | TTS tiếng Việt offline |
| Backend | FastAPI, SQLite evidence store, MJPEG/status APIs | Orchestrate replay và telemetry |
| Frontend | React, TypeScript, Vite | Driver HUD/Engineer Dashboard |
| Deployment | Docker, GCP + AWS evaluation, AAOS emulator, ARM64 package | Demo và đường edge tương lai |

## 5. Tính khả thi

- **Đã chứng minh:** replay offline, dashboard, TTS, event history, Traffic
  Context, fallback, Docker contract và AAOS HMI simulation.
- **Đang đánh giá:** model promotion, multi-lane quality, cloud latency, SLM
  explanation và TensorRT/ARM64 performance.
- **Chưa thể tuyên bố:** VinFast OEM API, CAN/GPS thật, camera calibration,
  closed-course safety certification hoặc Jetson Orin hardware benchmark.

## 6. Demo flow

1. Mở landing page và nhấn vào nút "Mở Demo".
2. Đăng nhập `driver` hoặc `engineer`.
3. Chọn video mẫu hoặc upload video được cho phép.
4. Driver xem HUD, video, hazard và audio; Engineer xem thêm metrics, event
   history, evidence packet, context mode và SLM status.
5. Pause/seek/đổi video để kiểm tra session isolation.
6. Đối chiếu `/api/health`, runtime provider và report replay.

## 7. Safety statement

RoadWatch chỉ là hệ thống cảnh báo/hỗ trợ lái. Tài xế luôn chịu trách nhiệm điều
khiển xe và phản ứng cuối cùng.
