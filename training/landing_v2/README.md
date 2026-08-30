# RoadWatch Copilot Landing — bản v2 (hero 2.5D)

Landing page độc lập giới thiệu RoadWatch bằng React, TypeScript, Tailwind CSS
và GSAP. Hero mô phỏng năm trạng thái ADAS; ba tình huống nguy hiểm đều hiển
thị câu cảnh báo đang được phát qua kênh loa. Đây là mô phỏng truyền thông,
không phải runtime ADAS hay audio Piper thật.

## Các mô hình đang chạy

Tầng 1 **không** dùng một backbone dùng chung với nhiều nhánh. Bản đang chạy
trong `web_demo` là bốn mô hình ONNX rời, nạp và suy luận độc lập, chạy so le
theo chu kỳ khung để giữ tải GPU. Nguồn sự thật là
`web_demo/configs/runtime.json` và `web_demo/configs/model_registry.json`.

| Việc | Mô hình | Chu kỳ |
| --- | --- | --- |
| Vật thể đường phố | `yolo11n.onnx` (COCO, lớp 0/1/2/3/5/7) | mỗi khung |
| Vạch làn + vùng chạy được | `yolop` / `twinlitenetplus_medium.onnx` | 1/2 khung |
| Biển báo | `roadwatch_detector_v2.onnx` | 1/5 khung |
| Số trên biển tốc độ | `roadwatch_speed_digits_v2.onnx` | theo biển |

Không có mô hình chiều sâu. Khoảng cách suy ra bằng hình học pinhole từ chiều
cao hộp bao (`reference_height * fy / pixel_height`, xem
`web_demo/backend/roadwatch/kinematics.py`), nên nó là ước lượng chứ không phải
phép đo — đó là lý do UI không hiển thị số mét.

Sơ đồ "Unified Perception Engine, một backbone ba nhánh" trong
`docs/ARCHITECTURE.md` là **thiết kế mục tiêu**, chưa phải thứ đang chạy. Landing
mô tả trạng thái hiện tại; đừng đồng bộ ngược từ sơ đồ đó.

## Chạy nhanh bằng Docker Compose

Yêu cầu duy nhất là Docker Desktop hoặc Docker Engine có Compose plugin.

```bash
cd training/landing_v2
docker compose up --build -d
```

Mở <http://localhost:8080>. Kiểm tra container:

```bash
docker compose ps
curl http://localhost:8080/healthz
```

Kết quả health endpoint phải là `ok`. Dừng và xóa container bằng:

```bash
docker compose down
```

Có thể đổi cổng host bằng biến `LANDING_PORT`, ví dụ:

```bash
LANDING_PORT=9090 docker compose up --build -d
```

## Gửi image cho người khác

Build và đóng image thành một file:

```bash
docker build -t roadwatch-landing:latest .
docker save -o roadwatch-landing.tar roadwatch-landing:latest
```

Người nhận chỉ cần file `roadwatch-landing.tar`, sau đó chạy:

```bash
docker load -i roadwatch-landing.tar
docker run --rm -p 8080:8080 roadwatch-landing:latest
```

Trang sẽ có tại <http://localhost:8080>. Cách này không yêu cầu người nhận có
Node.js, npm hoặc mã nguồn.

## Kết nối dashboard kỹ thuật (tùy chọn)

Bản standalone mặc định không giả định có RoadWatch dashboard, vì vậy CTA dẫn
tới phần bằng chứng trên chính landing. Nếu có một dashboard truy cập được từ
máy người xem, truyền URL lúc build:

```bash
docker build \
  --build-arg VITE_DEMO_URL=https://demo.example.com/app/ \
  -t roadwatch-landing:latest .
```

Với Compose, tạo file `.env` trong thư mục này:

```dotenv
LANDING_PORT=8080
VITE_DEMO_URL=https://demo.example.com/app/
```

Sau đó chạy lại `docker compose up --build -d`. Đây là biến build-time; đổi URL
thì phải rebuild image. Không đặt secret hoặc token vào URL.

## Chạy phát triển không dùng Docker

```bash
npm ci
npm run dev
```

Vite phục vụ tại <http://127.0.0.1:5373>.

## Kiểm tra

```bash
npm run verify
docker compose config
```

Static contract test khóa các guardrail: không hiển thị khoảng cách mét/TTC như
phép đo thật, đủ ba cảnh giọng nói, cọc tiêu không còn là chấm đỏ mơ hồ, đúng
ranh giới warning-only/R0 và không còn link `/app/` hỏng trong bản standalone.

## Cấu trúc đóng gói

- `Dockerfile`: build hai tầng; Node chỉ dùng để biên dịch, image cuối chạy
  Nginx non-root.
- `nginx.conf`: SPA fallback, gzip, cache static asset, security headers và
  endpoint `/healthz`.
- `docker-compose.yml`: port cấu hình được, filesystem read-only, bỏ Linux
  capabilities và bật `no-new-privileges`.
- `.dockerignore`: loại `node_modules`, `dist`, file môi trường và artifact tạm
  khỏi build context.

## Nguồn nội dung dự án

- `../../README.md`
- `../../web_demo/README.md`
- `../../web_demo/docs/MASTER_ACTION_PLAN.md`
- `../../web_demo/docs/TECHNOLOGY_STACK_AND_DIFFERENTIATORS.md`
- `../../web_demo/backend/roadwatch/alert_copy.py`
- `../../web_demo/backend/roadwatch/signs.py`

Landing vẫn tuân thủ ranh giới warning-only. Audio trong hero chỉ là biểu diễn
trực quan; Piper thật chạy trong RoadWatch app và cần user gesture theo chính
sách autoplay của trình duyệt.
