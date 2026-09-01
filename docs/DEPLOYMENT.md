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

GCP hiện phục vụ public UI và gateway cho demo; inference không chạy trên Cloud
Run. Service đang dùng là
[`c3-app-162`](https://c3-app-162-ivo7erh2oq-as.a.run.app) tại
`asia-southeast1` trong project `c3-app-162`.

Luồng hiện tại là:

```text
Browser HTTPS
  → Cloud Run c3-app-162 (React build + gateway)
  → /api/* proxy theo driver đã đăng nhập
  → EC2 GPU riêng của driver (FastAPI + model inference + replay + state)
```

### Boundary bắt buộc

- Cloud Run chỉ serve frontend và proxy API; không chứa model, voice, video,
  database inference hoặc session state.
- Browser không gọi HTTP trực tiếp tới EC2. Gateway chọn origin qua cấu hình
  `ROADWATCH_DRIVER_1_ORIGIN`, `ROADWATCH_DRIVER_2_ORIGIN` hoặc
  `ROADWATCH_DRIVER_3_ORIGIN`; origin không được hard-code vào frontend.
- Mỗi driver có một EC2 GPU và volume `models/media/data/voices/reports` riêng.
  Driver 1/2/3 không được dùng chung replay, tracker, event hay upload state.
- Video upload đi qua API gateway tới EC2 driver đã chọn; Cloud Run không lưu
  asset upload. Model/video nặng vẫn ngoài Git và được bootstrap trực tiếp vào
  EC2 theo allowlist + checksum.
- Artifact Registry chứa image Cloud Run; secret/origin chỉ đặt trong cấu hình
  runtime, không đưa credential hay Elastic IP vào repository.

### Kiểm tra và vận hành

```bash
# Lấy URL/revision đang ready
gcloud run services describe c3-app-162 \
  --project c3-app-162 --region asia-southeast1 \
  --format='value(status.url,status.latestReadyRevisionName)'

# Xem log gateway
gcloud run services logs read c3-app-162 \
  --project c3-app-162 --region asia-southeast1 --limit 100
```

Cloud Run health/HTML `200` chỉ chứng minh UI/gateway sẵn sàng. Gate E2E phải
đăng nhập đúng driver, chọn hoặc upload video, chạy replay và xác nhận trạng
thái/frame/event/audio từ EC2 tương ứng. Theo dõi riêng gateway latency/error,
EC2 inference E2E P50/P95, GPU utilization, VRAM, CPU, RAM và disk.

Khi thêm Driver 2/3, clone template EC2 sau gate Driver 1, cấp origin riêng và
set biến gateway tương ứng. Rollback bằng cách chuyển Cloud Run về revision
trước hoặc đưa origin driver về instance/release trước; không rollback bằng
xóa model/video đang dùng. Runbook đầy đủ:
[`web_demo/individual/DEPLOY_PERSONAL_EC2_GCP.md`](../web_demo/individual/DEPLOY_PERSONAL_EC2_GCP.md).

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
