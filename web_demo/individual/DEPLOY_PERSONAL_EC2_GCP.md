# RoadWatch demo cá nhân: EC2 GPU + Cloud Run gateway

Tài liệu này tái lập bản demo của nhánh `feature/roadwatch-ec2-gcp-e2e` cho
một owner riêng. Mỗi driver là một EC2 GPU độc lập; Cloud Run chỉ phục vụ UI và
proxy API. Không có model, video, inference state hay secret trong Cloud Run.

## 1. Kiến trúc và giới hạn

```text
Browser HTTPS
  -> Cloud Run c3-app-162 (React build + gateway)
  -> EC2 GPU Driver 1 :8000 (FastAPI, ONNX CUDA, SLM, replay, TTS)
```

- UI hiện không hiện selector driver. Gateway luôn route browser đến
  `driver-1`; driver 2/3 chỉ được cấu hình khi owner chủ động mở rộng.
- Upload video bị giới hạn 25 MB tại edge và gateway (UI chặn từ 24 MB để đủ
  multipart overhead). Upload được lưu vào volume `media` của EC2 Driver 1.
- `Dừng lại` là pause; `Tiếp tục` giữ run và metric. `Dừng phân tích` giữ
  snapshot cuối. `Bắt đầu phân tích từ đầu` tạo session/risk/tracker/metric mới.
- Đây là demo ADAS hỗ trợ cảnh báo, không điều khiển xe và không là bằng chứng
  production/xe thật.

## 2. Chuẩn bị owner

1. Có AWS account có quyền EC2, Elastic IP, Security Group và SSH key; có GCP
   project cùng quyền Cloud Run, Cloud Build và Artifact Registry.
2. Cài local `git`, Docker, AWS CLI và Google Cloud CLI (`gcloud auth login`,
   `gcloud config set project <PROJECT_ID>`). Không đưa file credential vào repo.
3. Clone source và checkout đúng branch:

```powershell
git clone https://github.com/KimNam2809/ADAS_FOR_FRONTIER_CAMERA.git
cd ADAS_FOR_FRONTIER_CAMERA
git fetch origin
git checkout feature/roadwatch-ec2-gcp-e2e
cd web_demo
```

4. Chuẩn bị asset ngoài Git theo layout dưới đây. Dùng link Drive do owner
   quản lý hoặc kho artifact nội bộ; tải trực tiếp trên EC2 để không đi qua
   laptop. Không commit model, video, voice, report hoặc `.pem`.

```text
web_demo/
  models/
    yolo11n.onnx
    roadwatch_detector_v2.onnx
    roadwatch_speed_digits_v2.onnx
    yolop_lane_detection_640.onnx
    qwen2.5-0.5b/
      config.json
      tokenizer.json
      onnx/model_q4f16.onnx
  voices/
    vi_VN-vais1000-medium.onnx
    vi_VN-vais1000-medium.onnx.json
  media/
    test_video1.mp4
  data/
  reports/
  vendor/
    onnxruntime_gpu-<known-good-arm64>.whl
```

Tên file chính xác phải khớp runtime resolution của `configs/default.json` và
`docker-compose.arm64-cloud.yml`. ARM64 Dockerfile cố ý yêu cầu một wheel ORT
CUDA đã build/kiểm chứng (`vendor/onnxruntime_gpu-*.whl`); PyPI không có wheel
CUDA ARM64/Python 3.10 phù hợp. Owner phải nhận đúng wheel known-good từ kho
artifact đã được kiểm chứng hoặc build lại theo runbook ORT riêng, rồi đặt nó
vào `vendor/` trước `docker compose ... --build`. Chạy hash/check runtime trước
release; không dùng artifact khác tên rồi tuyên bố cùng benchmark.

## 3. Dựng Driver 1 trên AWS

Tạo EC2 ở `ap-southeast-1`, loại ARM64 GPU tương thích `g5g.xlarge`, AMI Ubuntu
22.04 Deep Learning ARM64 có NVIDIA driver, ổ gp3 ít nhất 70 GB. Gắn Elastic IP
trước khi cấu hình gateway. Security Group tối thiểu: SSH 22 chỉ từ IP owner;
TCP 8000 từ Internet trong phase demo vì Cloud Run proxy qua Elastic IP. Không
mở Docker daemon hoặc credential service ra Internet.

Từ local, copy source (không copy `.git`, asset nặng hoặc key) rồi SSH:

```powershell
scp -i <key.pem> -r . ubuntu@<ELASTIC_IP>:/home/ubuntu/roadwatch
ssh -i <key.pem> ubuntu@<ELASTIC_IP>
cd /home/ubuntu/roadwatch/web_demo
```

Trên EC2 tải model/video/voice vào các thư mục layout ở §2 bằng công cụ được
owner cấp (ví dụ `gdown` với Drive đã public hoặc service-account riêng). Kiểm
tra trước khi build:

```bash
nvidia-smi
docker --version
docker compose version
find models voices media -maxdepth 3 -type f | sort
```

Build và chạy ARM64 GPU runtime:

```bash
cd /home/ubuntu/roadwatch/web_demo
docker compose -f docker-compose.arm64-cloud.yml up -d --build
docker compose -f docker-compose.arm64-cloud.yml ps
curl -fsS http://127.0.0.1:8000/api/health
```

Compose mount `models` và `voices` read-only; `media`, `data`, `reports` là
persisted bind mounts. Vì vậy `docker compose restart` không mất asset/session
database cần giữ. Các lệnh vận hành thường dùng:

```bash
docker compose -f docker-compose.arm64-cloud.yml logs -f --tail=200
docker compose -f docker-compose.arm64-cloud.yml restart
docker compose -f docker-compose.arm64-cloud.yml down       # không xóa volume/bind mount
nvidia-smi
df -h
```

Không chạy `down -v`, `docker system prune` hoặc xóa các thư mục asset trừ khi
owner đã kiểm tra target và đồng ý.

## 4. Gate E2E Driver 1

Đăng nhập demo (`driver`/`driver123` hoặc `engineer`/`engineer123`) qua API/UI,
chọn `test_video1.mp4`, bắt đầu phân tích và xác minh:

```bash
curl -fsS http://127.0.0.1:8000/api/health | jq .
```

- `models` object, sign, speed và lane đều `loaded=true` với
  `CUDAExecutionProvider`; không chấp nhận fallback CPU im lặng.
- `slm` enabled và provider/device CUDA theo cấu hình nếu asset Qwen có mặt.
- `/api/status` trong phiên có processed frame, tracks/lane/event hoặc
  degraded reason giải thích được; `error=null`.
- Sau `Dừng phân tích`, `processed_fps`, `display_fps`, latency, số frame và
  alert count đứng yên. Chỉ `Bắt đầu phân tích từ đầu` mới reset chúng.
- Ghi `processed_fps`, E2E p50/p95, GPU utilization/VRAM (`nvidia-smi`) và
  disk (`df -h`) vào báo cáo riêng, kèm video/window test. Không dùng một số
  FPS để suy diễn safety/Jetson result.

Nếu model provider không phải CUDA, dừng release, lấy container log/config và
kiểm tra driver/CUDA/ORT artifact; không bật CPU fallback để “pass” demo.

## 5. Deploy Cloud Run gateway

Đặt project cá nhân (ví dụ `c3-app-162`) và bật APIs cần thiết:

```bash
gcloud config set project <PROJECT_ID>
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com
gcloud artifacts repositories create roadwatch --repository-format=docker --location=asia-southeast1
```

Từ `web_demo/`, submit Cloud Build; origin phải là Elastic IP của Driver 1,
không có trailing path:

```bash
gcloud builds submit \
  --config deploy/gcp/cloudbuild-gateway.yaml \
  --substitutions _DRIVER_1_ORIGIN=http://<ELASTIC_IP>:8000 \
  .
```

Cloud Build deploy service tên `c3-app-162` tại `asia-southeast1`; URL public
mặc định có dạng `https://c3-app-162-<hash>-as.a.run.app`. Tên GCP project không
phải hostname; phần `<hash>` do Cloud Run sinh ra. Kiểm tra:

```bash
gcloud run services describe c3-app-162 --region asia-southeast1 --format='value(status.url)'
curl -fsS https://<RUN_URL_HOST>/gateway-health
```

Gateway chỉ proxy `/api/*` và `/ws`; React static asset được serve từ image
gateway. `min=0,max=1`, không chứa model/video. Tăng `min` chỉ khi owner chấp
nhận chi phí warm instance. Nếu origin EC2 đổi, chạy Cloud Build lại với IP mới
hoặc update service environment có chủ đích; không hard-code IP vào frontend.

## 6. Driver 2/3 và rollback

Khi Driver 1 đã pass, snapshot AMI/image/config và ghi version/hash asset.
Mỗi driver mới có EC2 GPU, Elastic IP và thư mục asset riêng. Bổ sung
`ROADWATCH_DRIVER_2_ORIGIN` hoặc `ROADWATCH_DRIVER_3_ORIGIN` ở Cloud Run chỉ
khi có authentication/route policy cho người dùng tương ứng; UI công khai vẫn
đi Driver 1.

Rollback software: deploy lại Cloud Run revision trước hoặc checkout commit
trước, build gateway lại; trên EC2 dùng image/tag compose đã biết tốt. Rollback
không xóa EBS asset, model, video, `data` hay report. Nếu Driver 1 unavailable,
gateway trả 502/503 rõ ràng thay vì chuyển ngầm sang một driver khác.
