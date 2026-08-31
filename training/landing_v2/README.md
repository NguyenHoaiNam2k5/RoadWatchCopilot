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

## Khối 3D — tự host, không gọi CDN

Dải tối giữa mục Nhận thức và Bằng chứng nhúng cảnh `roadwatch-a01-corridor`
từ `training/Roadwatch 3D Models`. Ba quyết định kỹ thuật:

**Nhúng bằng iframe, không import three.js vào bundle.** Bundle chính chỉ tăng
0.4 kB. three.js chỉ tải khi người xem cuộn tới (`loading="lazy"`), ngữ cảnh
WebGL nằm riêng nên không tranh chấp luồng với vòng vẽ canvas của hero, và nếu
khối này hỏng thì phần còn lại của trang vẫn chạy.

**three.js nằm trong `public/3d/vendor/`, không lấy từ unpkg.** Bản gốc khai
importmap trỏ ra CDN. Trong phòng bảo vệ không có mạng, đó không phải "chậm
hơn" mà là khối 3D trắng trơn. Đã ghim `three@0.184.0` vào chính image. Khối
`integrity` bị bỏ vì các file giờ same-origin trong image, SRI không thêm bảo
đảm nào. Contract test khoá điều này: một dòng importmap trỏ ra CDN là test đổ.

**Bỏ tiêu đề riêng và thanh tải OBJ/GLB của cảnh.** Dải trên trang đã có tiêu
đề; thanh export là công cụ nội bộ, không thuộc về landing.

| | |
| --- | ---: |
| Bundle chính | 125.32 kB gzip (+0.4 kB) |
| Tài sản 3D trong image | 2.3 MB trên đĩa |
| three.js truyền thật (nginx gzip) | 131 kB + 289 kB |

Tài sản 3D chỉ tải khi cuộn tới khối đó, nên người chỉ xem hero không trả gì.

Nhãn trên khối ghi rõ **mô hình khái niệm, không phải đầu ra runtime** — nó
dùng để giải thích hình học, còn số đo thật nằm ở mục Bằng chứng ngay dưới.

## Hero: tám cảnh, xe con và xe tải xen kẽ

Vòng lặp 30 giây, nhãn timeline theo đúng thứ tự:

| Nhãn | Giây | Xe chủ | Trạng thái |
| --- | ---: | --- | --- |
| `lane` | 0 | xe con | đang chạy |
| `detect` | 3 | xe con | đang chạy |
| `fcw` | 6 | xe con | đang chạy |
| `cutin` | 9 | xe con | đang chạy |
| `vru` | 12 | xe con | đang chạy |
| `blindspot` | 14.8 | **xe tải** | **kịch bản mục tiêu** |
| `distract` | 18.6 | xe con | đang chạy |
| `weather` | 22 | **xe tải** | đang chạy |

Vòng lặp liền mạch: `WORLD_SPAN = 612` là bội của `lcm(9, 51)` nên vạch kẻ và
dãy nhà đều khớp khi quay lại đầu. Tốc độ biểu kiến ≈ 20.4 m/s (~73 km/h).

### Ba cảnh mới, và ranh giới của chúng

**Điểm mù** — xe máy chạy ngang ca-bin xe tải. Hệ chỉ có **một camera hướng
trước**, nên vùng ngang và sau xe là mù thật. Cảnh vẽ vùng đó bằng gạch chéo và
**cố ý không vẽ hộp bao** quanh xe máy: không có gì để bám. Nhãn `KỊCH BẢN MỤC
TIÊU` hiện ngay trên khung. Cần cảm biến bên/sau mới làm được.

**Tài xế rời mắt** — ban đầu mình định dựng "hệ phát hiện tài xế mất tập trung".
Sai: không có camera hướng tài xế trong bản đang chạy. Cảnh được dựng lại theo
đúng thứ hệ làm được — **xe trước phanh, cảnh báo hướng trước vẫn nổ**, và
chính nó mới là thứ cứu tình huống này. Câu phát ra là câu thật trong
`alert_copy.py`.

**Mưa mù** — cảnh này phải cho thấy cả hai vế, vì bản dựng đầu chỉ có vế mất:

1. **Nhánh làn hỏng trước.** Màn mưa che phần xa, đúng nơi vạch kẻ biến mất đầu
   tiên. Quỹ đạo co lại và nhạt đi; cổng `lane_quality_min` trong `risk.py`
   khoá cảnh báo lệch làn thay vì đoán.
2. **Nhánh vật thể không hỏng theo.** Xe phía trước hiện ra rất mờ vì bị màn
   mưa phủ lên — đúng như mắt người thấy — nhưng **hộp bao vẽ SAU màn mưa nên
   vẫn sắc nét**, và cảnh báo va chạm vẫn nổ. Khoảng cách giữa hai thứ đó
   chính là lợi ích của hệ trong điều kiện này.

Thứ tự vẽ là chỗ then chốt: vật thể ở lớp 5, màn mưa ở lớp 6c, hộp bao ở lớp 7.
Đảo thứ tự thì lập luận biến mất.

Hai ảnh đêm trong mục Nhận thức là bằng chứng đo được cho đúng lập luận này:
làn 0%, nhưng vẫn bắt được 13 vật thể.

Contract test khoá cả tám nhãn, khoá chuỗi `KỊCH BẢN MỤC TIÊU`, và khoá việc
cảnh điểm mù không được vẽ hộp bao.

## Ảnh bằng chứng trên trang là ảnh tự chạy

Các khung hình trong mục "Nhận thức" đều sinh từ `web_demo/media/test_video3.mp4`
(md5 `c676ed5b…`, trùng `data/test/test_video3.mp4`), chạy qua hai bộ model:

```bash
# bộ ĐANG CHẠY — nạp PerceptionEngine với chính configs/runtime.json
/usr/bin/python3.14 training/landing_v2/tools/render_webdemo_frames.py \
    --start 1545 --frames 2 --stride 375 --out /tmp/wd

# dòng NGHIÊN CỨU — layer1_pipeline_v2, chỉ thay màu vẽ, giữ nguyên model
python training/landing_v2/tools/render_layer1v2_frames.py \
    --start-frame 1500 --frames 700 --outdir /tmp/l1v2 --name tv3 --no-ocr
```

`render_layer1v2_frames.py` cần `pydantic` (có trong `requirements.txt` của
pipeline). Nếu Python hệ thống bị PEP 668 chặn, tạo venv kế thừa site-packages:
`python3.14 -m venv --system-site-packages .venv-l1 && .venv-l1/bin/pip install pydantic`.

Script đó **chỉ** ghi đè bảng màu và bỏ panel HUD; model, ngưỡng, lịch chạy giữ
nguyên. Nó cũng vô hiệu hoá nhãn chữ trên hộp — nhãn gốc in kèm `12.4m`, mà
landing cố ý không hiển thị khoảng cách như một phép đo.

### Vì sao ảnh không bị "dán vào"

Ba lớp, theo thứ tự quan trọng:

1. **Overlay vẽ bằng token màu của trang ngay từ lúc suy luận** — xanh
   `--signal` cho vật thể, đỏ `--state-alert` cho vạch kẻ. Đây là phần ăn thua;
   đổi màu sau bằng CSS filter sẽ làm hỏng cả ảnh nền.
2. **Chỉnh tông khi xuất** (`tools/grade_evidence.py`): giảm bão hoà còn 0.72 để
   trời và cây thôi tranh chấp với overlay, rồi kéo ảnh về phía `--surface-0`,
   nâng vùng tối nhiều hơn vùng sáng.
3. **Đóng khung** — ảnh nằm trong nền `surface-2` có `ring-1 ring-border`, chú
   thích dùng đúng cỡ chữ mono của các hình khác trên trang.

Contract test khoá cặp ảnh: mỗi khung so sánh phải có đủ hai nửa, và dòng
nghiên cứu luôn phải mang nhãn chưa triển khai.

## Giọng nói trên trang là giọng thật

Mục "cảnh báo giọng nói" phát file `.mp3` do **chính Piper của web_demo** sinh
ra, không phải giọng thu riêng. Script gọi thẳng `PiperSynthesizer` trong
`web_demo/backend/roadwatch/tts.py`, nên câu nghe được đi qua cùng đường
`validate_alert_message` và cùng voice `vi_VN-vais1000-medium` với runtime.

```bash
edge_agent/.venv/bin/python training/landing_v2/tools/gen_voice.py
```

Chạy từ gốc repo. File ra nằm ở `public/voice/`, kèm `manifest.json` ghi
provider, độ dài và thời gian tổng hợp từng câu. Tổng dung lượng ~69 KB cho 7
câu (mp3 mono 48 kbps) — nằm ngoài bundle JS, tải lười khi người xem bấm phát.

Hai dòng HUD (`biển cấm đi vào chưa rõ hướng`, `nhiều biển tốc độ`) **cố ý
không có file**: chúng không bao giờ ra loa. Contract test khoá điều này theo
cả hai chiều — câu ra loa phải có file khớp đúng chuỗi hiển thị, dòng HUD phải
không có file nào.

Piper có lấy mẫu ngẫu nhiên nên độ dài mỗi lần sinh lệch vài chục mili-giây.
Số giây hiển thị trên trang lấy từ `manifest.json`, vì vậy sau khi chạy lại
script phải đồng bộ trường `seconds` trong `ALERTS` (`src/App.tsx`).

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
- `../../web_demo/evaluation/rw0*.json`, `rw1*.json` — sổ cổng chất lượng
- `../../web_demo/reports/LAYER1_TEST_MODELS_BENCHMARK_20260828.md` — độ trễ
- `../../training/layer1_pipeline_v2/README.md` — độ phủ làn v1/v2, ngân sách Orin

### Số liệu cổng đi kèm dưới dạng snapshot

Thư mục này phải build được trong Docker (context chỉ có chính nó) và phải zip
gửi người khác test, nên test **không** đọc ra ngoài `web_demo/`. Trạng thái
cổng được chụp vào `src/data/gates.json` kèm SHA-256 của từng file nguồn:

```bash
/usr/bin/python3.14 training/landing_v2/tools/snapshot_gates.py
```

Hai phép kiểm chạy tách nhau:

- **Luôn chạy** — trang phải khớp snapshot: trạng thái từng cổng, `recall 0.44
  (8/18)`, `metric_ttc_alerting_allowed = false`, `training_blocked = true`, và
  độ trễ ứng viên vẫn cao hơn bản đang chạy ở cả ba nhánh. Nếu số đảo chiều thì
  lập luận "giữ baseline" trên trang sai, và test phải đổ.
- **Chỉ khi có repo đầy đủ** — snapshot phải khớp SHA-256 của
  `web_demo/evaluation/*.json`. Trong Docker và trong bản zip, phép này tự bỏ
  qua thay vì đổ.

Đổi số liệu ở `web_demo/evaluation` mà quên chạy lại snapshot thì phép thứ hai
sẽ bắt được ngay khi build trong repo.

Landing vẫn tuân thủ ranh giới warning-only. Audio trong hero chỉ là biểu diễn
trực quan; Piper thật chạy trong RoadWatch app và cần user gesture theo chính
sách autoplay của trình duyệt.
