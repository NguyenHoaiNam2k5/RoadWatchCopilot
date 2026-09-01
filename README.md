# 🚗 RoadWatch Copilot

Trợ lý cảnh báo ADAS đa phương thức cho camera trước. Pipeline perception,
tracking, risk và cảnh báo chạy trên edge/runtime GPU; bản demo web công khai
cho phép replay video, xem HUD/Engineer Dashboard và phát cảnh báo tiếng Việt.
RoadWatch chỉ hỗ trợ cảnh báo, không tự lái, phanh hay điều khiển xe.

👉 **[Tài liệu chi tiết: Project Brief & PRD](docs/PROJECT_BRIEF.md)**

---

## 🌐 Bản demo trực tuyến

Mở demo tại **[c3-app-162 trên Cloud Run](https://c3-app-162-ivo7erh2oq-as.a.run.app)**.

Luồng triển khai demo hiện tại:

```text
Browser HTTPS
  → Cloud Run c3-app-162 (React UI + API gateway mỏng)
  → EC2 GPU theo driver (FastAPI + ONNX CUDA + replay + tracking + risk + TTS/SLM)
```

Cloud Run không chạy model, không giữ inference session và không chứa model/video.
Mọi `/api/*` được gateway chuyển tiếp đến EC2 của driver đã chọn; mỗi driver có
state, model và media riêng. Hướng dẫn tái lập EC2 + Cloud Run, upload video và
rollback nằm tại [`docs/DEPLOY_PERSONAL_EC2_GCP.md`](docs/DEPLOY_PERSONAL_EC2_GCP.md).

---

## 🗄️ Lưu trữ Dữ liệu lớn (Data, Models, Video)

⚠️ **LƯU Ý QUAN TRỌNG:**
Toàn bộ các file dung lượng lớn như Data, Models (weights) và Video test vui lòng **KHÔNG** push lên GitHub để tránh làm nặng repo.
👉 **[Thư mục Google Drive Dự Án (Data, Models, Video)](https://drive.google.com/drive/folders/101hWUR17bBsLCQosFhrpfXcMemkzBFgk?usp=drive_link)**

---

## 🛣️ Chạy RoadWatch local để kiểm thử

Thư mục `web_demo/` là bản chạy local của RoadWatch. Cách này phù hợp để kiểm
tra video, hazard banner, lane/sign detection và TTS mà không cần deploy cloud.

Yêu cầu tối thiểu trên Windows:

- Python 3.10–3.12.
- Node.js 20+ và npm.
- PowerShell.
- Các model/video demo được tải riêng theo hướng dẫn trong
  [`web_demo/README.md`](web_demo/README.md); file nặng không được commit vào
  GitHub.

```powershell
# Sau khi clone repo
cd P-162\web_demo

# Nếu Python đã có trong PATH
.\scripts\setup.ps1

# Hoặc chỉ rõ Python trên máy
.\scripts\setup.ps1 -PythonExe "C:\path\to\python.exe"

# Khởi chạy backend FastAPI và frontend local
.\scripts\start.ps1
```

Mở [http://localhost:8000](http://localhost:8000). Script setup sẽ tạo virtual
environment, cài dependency, build frontend và tải Piper Vietnamese voice. Hãy
đặt model vào `web_demo/models/` và video vào `web_demo/media/` trước khi test
đầy đủ. Kiểm tra nhanh hệ thống bằng:

```powershell
.\scripts\test.ps1
```

Tài khoản demo:

| Vai trò | Username | Password | Quyền chính |
|---|---|---|---|
| Tài xế | `driver` | `driver123` | Driver HUD, chọn và chạy video |
| Kỹ sư ADAS | `engineer` | `engineer123` | Engineer Dashboard, metrics và cấu hình có audit |

Đây là tài khoản dành cho demo local. RoadWatch chỉ đưa ra cảnh báo hỗ trợ,
không tự lái, không phanh và không đánh lái. Nếu thiếu model/video, API health sẽ
báo trạng thái degraded thay vì coi hệ thống đã sẵn sàng.

---

## 🧠 Kiến trúc hiện hành: deterministic alert, optional SLM

Đường chạy demo đang dùng nằm ở `web_demo/`. Cảnh báo critical được quyết định
bởi logic deterministic; SLM chỉ bổ sung giải thích sau khi event đã được chấp
nhận. Không có thành phần nào trong project điều khiển ga, phanh hoặc lái.

```text
Video/camera
  → Perception (object + traffic sign/speed + lane/drivable area)
  → Tracking + temporal evidence + image-space kinematics
  → RiskEngine + Traffic Context + AlertGovernor
  → canonical event → HUD / SQLite evidence / beep + Piper TTS
  └→ optional Qwen SLM explanation (background, accepted event only)
```

### 1. Perception và evidence theo thời gian

- Object baseline là YOLO11n; traffic-sign detector, speed-value classifier và
  YOLOP lane/drivable-area là các head độc lập. UFLDv2, TwinLiteNet+ và các
  detector fine-tune chỉ là candidate có promotion gate riêng.
- `web_demo/backend/roadwatch/perception.py` chọn ONNX Runtime provider theo
  môi trường. Windows có thể dùng DirectML; local không có GPU phù hợp có thể
  degraded về CPU. Trên EC2 ARM64 GPU, acceptance gate yêu cầu object, sign,
  speed và lane đều báo `CUDAExecutionProvider`; CPU fallback không được coi là
  deploy pass.
- Track giữ ID, lịch sử, class evidence, lateral motion và closing trend.
  Khi không có CAN, radar, depth sensor và camera calibration hợp lệ, các đại
  lượng chỉ là image-space proxy: không công bố khoảng cách mét, ego speed hay
  TTC như ground truth.

### 2. Risk, context và điều phối cảnh báo

`RiskEngine` sinh FCW, lead-vehicle braking proxy, vulnerable road user,
cut-in, cross-traffic, LDW và traffic/speed-sign event. `AlertGovernor` quyết
định severity, temporal confirmation, debounce, cooldown, deduplication,
preemption và suppression. Traffic Context v1 có các mode `off`, `shadow` và
`enforce` để giảm alert overload ở giao thông đông; default demo là `enforce`.

HUD, event history, SQLite evidence và audio đều dùng cùng canonical event ID,
tránh banner/TTS diễn giải khác nhau. Piper `vi_VN-vais1000-medium` (nhãn demo
**Trúc Ly**) là TTS baseline. Trong web/EC2 demo, browser là audio owner để
phát WAV cho người dùng; single-owner lock ngăn audio overlap. VieNeu chỉ là
candidate A/B, không phải release default.

### 3. SLM giải thích, không ra quyết định

Qwen2.5-0.5B-Instruct Q4F16 chạy qua ONNX Runtime CUDA trong profile EC2 khi
được bật. Local default để SLM tắt. Worker FIFO có queue hữu hạn chỉ nhận event
đã qua `AlertGovernor`, đóng gói evidence có cấu trúc, validate identity/value/
threshold/format rồi lưu explanation. Model thiếu, queue đầy, quá hạn hoặc output
không hợp lệ đều trả fallback xác định; warning/HUD/audio critical vẫn tiếp tục.

SLM không được tạo event, thay severity, cập nhật threshold, suy ra TTC/khoảng
cách thực hay phát lệnh lái xe. Đây là lớp giải thích kỹ thuật bất đồng bộ, không
nằm trên critical path.

### 4. Các plane chạy thực tế

| Plane | Vai trò thực tế | Giới hạn |
|---|---|---|
| Windows local | Development, replay, test, DirectML/CPU smoke | Không đại diện cho performance edge GPU |
| EC2 ARM64 GPU | Driver runtime: FastAPI, ONNX CUDA, replay, state, TTS/SLM | G5g/T4G là proxy ARM64, không phải Jetson benchmark |
| Cloud Run `c3-app-162` | React build và same-origin API gateway | Không có model, video, inference state hay session state |
| AAOS emulator | HMI/vehicle-contract simulation | Chưa có OEM/VinFast vehicle API |

Browser chỉ gọi Cloud Run qua HTTPS; gateway chuyển `/api/*`, stream và upload
giới hạn tới EC2 đúng driver. Mỗi driver có EC2, model/media/data/state riêng.
Xem [architecture](docs/ARCHITECTURE.md), [deployment guide](docs/DEPLOYMENT.md)
và [runbook EC2 + Cloud Run](docs/DEPLOY_PERSONAL_EC2_GCP.md).

> TensorRT/INT8 và Jetson là hướng readiness tương lai, không phải runtime đã
> benchmark/triển khai của demo hiện tại.

---

## 📁 Cấu trúc repository

```text
P-162/
├── web_demo/             # Runtime demo chính: FastAPI, React/Vite, risk, TTS, SLM, gateway
│   ├── backend/roadwatch/ # Perception orchestration, tracking, risk, alert, audio, SLM
│   ├── frontend/          # Landing, Driver HUD và Engineer Dashboard
│   ├── gateway/           # Cloud Run same-origin proxy theo driver
│   ├── configs/           # Default/release configuration
│   ├── tests/             # Unit, contract và regression tests
│   └── docker-compose.arm64-cloud.yml
├── edge_agent/           # Prototype Layer 1–4 và test/reference lịch sử
├── training/             # Fine-tune, export và evaluation nghiên cứu; không là runtime web demo
├── docs/                 # Kiến trúc, deployment, safety, journal và worklog
├── eval/                 # Evaluation report và benchmark evidence
├── presentation/         # Pitch deck và demo materials
├── docker-compose.yml    # Compose legacy/compatibility ở cấp repository
└── Makefile              # Lệnh legacy/utility; xem web_demo README cho đường chạy hiện hành
```

Để chạy local hoặc tái lập deploy, dùng hướng dẫn trong
[`web_demo/README.md`](web_demo/README.md) và runbook EC2/GCP, thay vì suy ra
runtime từ compose root cũ.

---

## 🛠 Tech stack đang dùng

| Thành phần | Công nghệ / trạng thái |
|---|---|
| Perception | YOLO11n, traffic-sign detector, speed classifier, YOLOP; ONNX là đường deploy GPU |
| Runtime inference | ONNX Runtime: DirectML/CPU local, CUDA trên EC2 ARM64 release |
| Decision path | Python, OpenCV, tracking, image-space kinematics, RiskEngine, AlertGovernor, Traffic Context |
| SLM | Qwen2.5-0.5B-Instruct Q4F16, ONNX Runtime CUDA, async validated explanation |
| Backend/data | FastAPI, Uvicorn, WebSocket, SQLite evidence/history |
| HMI/audio | React, TypeScript, Vite, browser Web Audio, Piper Vietnamese TTS |
| Deploy | Docker Compose ARM64 on EC2; Node/Express gateway + Cloud Build/Cloud Run |

---

## 📋 Deliverables Demo Day

| # | Deliverable | Vị trí / trạng thái |
|---|---|---|
| 1 | Source code | `web_demo/`, `edge_agent/`, `training/` — có |
| 2 | README | [README.md](README.md) — có |
| 3 | Architecture | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — có |
| 4 | AI usage logs | Hooks + auto-submit khi push — có |
| 5 | Live URL | [Cloud Run: c3-app-162](https://c3-app-162-ivo7erh2oq-as.a.run.app) — HTTP 200 đã kiểm tra |
| 6 | Video demo | `presentation/` — cần bổ sung video final |
| 7 | Pitch deck | [`presentation/pitch_deck.pptx`](presentation/pitch_deck.pptx) — có, cần chốt nội dung final |
| 8 | Development journal | [docs/JOURNAL.md](docs/JOURNAL.md) — có |
| 9 | Worklog | [docs/WORKLOG.md](docs/WORKLOG.md) — có, tiếp tục cập nhật evidence contributor |
| 10 | Evaluation evidence | `eval/` — report có khung, cần điền kết quả/artefact final |

---

## 📊 AI Usage Logging

Repository có hooks cho Claude Code, Cursor, Codex CLI, Gemini CLI, GitHub
Copilot và Antigravity. Hook ghi vào `.ai-log/session.jsonl` và pre-push submit
lên grading server khi có entry mới. Cài một lần sau khi clone:

```bash
bash scripts/setup_hooks.sh
```

Với công cụ không có hook, dùng logger thủ công:

```bash
bash scripts/_pyrun.sh scripts/log_manual.py --tool chatgpt --prompt "What you asked"
```

Không commit `.ai-log`, token hoặc transcript nhạy cảm.

---

## 📖 Technical guidebook

[Technical guidebook của BTC](https://phoenix.note.transformerlabs.ai/technical-book)

Đăng nhập bằng GitHub account đã được BTC mời; không hard-code tên cohort cũ vào
hướng dẫn vận hành dự án.
