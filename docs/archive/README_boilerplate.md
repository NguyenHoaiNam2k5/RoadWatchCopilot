# RoadWatch Copilot — README Blueprint

Đây là bản README blueprint dựa trên template P-162, được điều chỉnh cho
RoadWatch. README phát hành chính thức nằm ở root của repository sản phẩm.

## Vấn đề

Giao thông hỗn hợp Việt Nam tạo nhiều object trong camera trước. Cảnh báo theo
box đơn lẻ dễ gây alert fatigue, trong khi cloud-only inference không phù hợp
cho critical warning có yêu cầu latency thấp.

## Giải pháp

- Perception object/sign/lane trên edge.
- Tracking, path conflict và risk rules có temporal confirmation.
- Traffic Context phân biệt dense traffic an toàn với nguy cơ ảnh hưởng ego path.
- AlertGovernor chọn một cảnh báo ưu tiên và chống duplicate.
- Piper TTS tiếng Việt, beep và HUD; không điều khiển xe.

## Target users

- Driver: nhận cảnh báo ngắn, rõ đối tượng/vị trí/hành động.
- Engineer ADAS: replay, HITL, event history, metrics và evidence packet.

## Tech stack

| Layer | Technology |
|---|---|
| Perception | YOLO11/ONNX, traffic-sign detector, YOLOP/TwinLiteNet |
| Tracking/Risk | ByteTrack-style association, deterministic Python rules |
| Backend | FastAPI, SQLite, MJPEG/status APIs |
| Frontend | React, TypeScript, Vite |
| Audio | Piper `vi_VN-vais1000-medium` |
| Deployment | Docker, GCP evaluation, AAOS emulator, ARM64 package |

## Quick Start

```powershell
.\scripts\setup.ps1
.\scripts\start.ps1
```

Đọc README root để tải model/media ngoài Git, đăng nhập demo và xử lý fallback.

## Safety

RoadWatch chỉ cảnh báo/hỗ trợ. Không tự phanh, đánh lái, tăng ga hoặc gửi lệnh
đến xe thật. AAOS/Cloud hiện là simulation/evaluation plane nếu chưa có OEM API.

## Deliverables

- Source code và README
- Architecture diagram
- Docker/deployment configuration
- Event/latency/model evaluation evidence
- Demo UI, AAOS simulation và fallback runbook
