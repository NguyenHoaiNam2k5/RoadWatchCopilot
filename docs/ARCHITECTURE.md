# RoadWatch Copilot — Architecture

## System overview

RoadWatch là pipeline cảnh báo hỗ trợ lái camera trước. Ba model perception độc
lập được nối bởi `Perception Orchestrator`; các quyết định critical sau đó chạy
qua tracking, image-space motion, risk rules, Traffic Context và AlertGovernor.

```mermaid
graph TD
  Camera[Video replay / front camera] --> Orchestrator[Perception Orchestrator]
  Orchestrator --> Object[YOLO road-user detector]
  Orchestrator --> Sign[VN traffic-sign detector + speed classifier]
  Orchestrator --> Lane[YOLOP / TwinLiteNet lane + drivable area]
  Object --> Track[Tracking + temporal evidence]
  Sign --> Track
  Lane --> Track
  Track --> Risk[Risk Engine]
  Risk --> Context[Traffic Context v1]
  Context --> Governor[AlertGovernor]
  Governor --> Canonical[Canonical event]
  Canonical --> HUD[Driver HUD / Engineer Dashboard]
  Canonical --> Audio[Beep + Piper TTS]
  Canonical --> Store[SQLite evidence/history]
  Store --> API[FastAPI status/events/media]
  API --> Web[React/Vite web]
  Canonical -. accepted event only .-> SLM[Optional SLM explanation]
  Web --> AAOS[AAOS HMI simulation]
```

## Tầng 1 — Ingestion và perception

- Input có `session_id`, source ID, timestamp và frame index.
- Object model nhận diện person, bicycle, motorcycle, car, bus, truck.
- Sign model xử lý biển Việt Nam, speed value, temporal confirmation và lane relevance.
- Lane model phát lane/drivable-area; lane quality thấp thì khóa LDW.
- Ba model không chia sẻ weights; orchestration chia sẻ resize/buffer khi có thể.

## Tầng 2 — Tracking và kinematics proxy

Tracking duy trì ID, history, lateral motion, closing trend và occlusion evidence.
Khi chưa có camera calibration, CAN, radar hoặc depth sensor, hệ thống chỉ dùng
image-space proxy; không báo khoảng cách mét hoặc ego speed như ground truth.

## Tầng 3 — Risk, context và alert

- Risk Engine sinh FCW, VRU, cut-in, cross-traffic, lead-braking proxy và LDW.
- Traffic Context nhận biết `normal`/`dense` bằng confirmed road-user tracks,
  road occupancy và two-wheeler count.
- Dense low-risk event chuyển HUD-only; critical luôn được ưu tiên.
- AlertGovernor debounce, cooldown, dedupe, severity và preemption.
- Banner/TTS/history dùng cùng canonical event; không có text mapping độc lập.

## Tầng 4 — Audio và optional SLM

Piper `vi_VN-vais1000-medium` là release baseline offline. Audio owner chỉ được
là browser hoặc server trong một session. SLM chỉ giải thích event đã accepted,
chạy background và fallback khi thiếu model/timeout/validator fail.

## Deployment planes

| Plane | Vai trò | Giới hạn |
|---|---|---|
| Windows/AMD local | Development, replay, demo | Không đại diện Jetson |
| GCP Cloud Run | Public web/evaluation/HITL | Có cold start/queue; không critical edge |
| AAOS emulator | HMI/vehicle contract simulation | Chưa có VinFast OEM API |
| ARM64/Jetson | Target edge production | Cần benchmark target thật |

## Safety guardrails

- Không tự phanh, đánh lái, tăng ga hoặc gửi actuator command.
- Không để SLM/LLM trong critical path.
- Candidate fail gate thì giữ baseline model/Piper/context `off`.
- Không tuyên bố safety certification, VinFast integration hoặc Jetson FPS khi
  chưa có bằng chứng tương ứng.
