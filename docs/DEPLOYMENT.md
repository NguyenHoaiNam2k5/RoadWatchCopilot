# RoadWatch Deployment Guide

Tài liệu này mô tả bốn plane triển khai. Critical warning phải hướng tới edge;
public cloud chỉ là evaluation/dashboard plane khi chưa có vehicle integration.

## 1. Local Windows — đường chạy demo chính

Máy phát triển hiện tại là Windows x64. Local dùng cho replay, UI, test và benchmark; không dùng full fine-tune.

```powershell
.\scripts\setup.ps1
.\scripts\start.ps1
```

Có thể chọn runtime DirectML/CPU theo cấu hình đã được kiểm chứng. Model và video
nặng được tải ngoài Git theo README; không đặt secret vào source.

## 2. Local Docker

```bash
docker compose up -d --build
docker compose logs -f
docker compose down
```

Kiểm tra `GET /api/health` trước khi mở frontend. Database, upload và cache phải
được mount vào volume phù hợp; container không được phát actuator command.

## 3. Public GCP — evaluation plane

GCP phục vụ dashboard, replay và HITL cho ban tổ chức. Luồng an toàn là:

```text
Browser → Cloud Run Web/API → allowlisted model/media assets
       → bounded replay worker → status/events/audio → Browser
```

Khuyến nghị:

- Cloud Run cho FastAPI/web service.
- Cloud Storage cho model/video/voice đã được allowlist và checksum.
- Artifact Registry cho container image.
- Secret Manager cho secret runtime.
- Cloud Logging/Monitoring cho latency, error và cold start.
- Không upload model/video vào Git chỉ vì `.gitignore`; cloud phải bootstrap
  artifact riêng và xác minh hash.

Cloud replay không đại diện cho edge latency. Đo riêng queue time, cold start,
inference time và E2E P50/P95.

## 4. AAOS Emulator

AAOS app là HMI simulation: import video local, chạy nền và render Driver HUD.
Khi emulator không truy cập backend host, dùng `10.0.2.2` đúng với Android
emulator và đảm bảo FastAPI bind `0.0.0.0`; không dùng địa chỉ loopback của
emulator. GPS phải hiển thị `SIMULATED` hoặc dữ liệu mock, không giả vờ là GPS xe.

```text
AAOS WebView/HMI → local bridge/API → video replay → HUD/audio
```

Production integration cần OEM permission, camera service, audio focus, power
policy và vehicle property contract; hiện chưa có các quyền này.

## 5. ARM64/Jetson readiness

- Đóng gói ARM64 bằng Dockerfile/manifest riêng.
- Export ONNX và benchmark TensorRT FP16/INT8 trên target thực.
- Giới hạn thread, batch=1, bounded queue và không chạy SLM trong critical path.
- EC2 ARM64/GPU chỉ là proxy; không được gọi là benchmark Jetson Orin thật.

## 6. Fallback và release

```text
Candidate model/runtime
   ↓ fail health/metric
Promoted baseline + Piper + Traffic Context off
```

Giữ revision Cloud Run, image tag, model hash và config hash để rollback. Không
xóa artifact cũ trong cùng một release window.
