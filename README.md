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
rollback nằm tại [`web_demo/individual/DEPLOY_PERSONAL_EC2_GCP.md`](web_demo/individual/DEPLOY_PERSONAL_EC2_GCP.md).

---

## 🗄️ Lưu trữ Dữ liệu lớn (Data, Models, Video)

⚠️ **LƯU Ý QUAN TRỌNG:**
Toàn bộ các file dung lượng lớn như Data, Models (weights) và Video test vui lòng **KHÔNG** push lên GitHub để tránh làm nặng repo.
👉 **[Thư mục Google Drive Dự Án (Data, Models, Video)](https://drive.google.com/drive/folders/101hWUR17bBsLCQosFhrpfXcMemkzBFgk?usp=drive_link)**

---

## ⚡ Quick Start (Monorepo)

Dự án được cấu trúc theo dạng Monorepo với 3 thành phần độc lập, có thể chạy chung bằng Docker Compose để mô phỏng (Demo Day).

```bash
# Clone dự án
git clone https://github.com/AI20K-Build-Phase-Cohort-3/P-162.git
cd P-162

# Chạy toàn bộ hệ thống bằng Docker (Web Dashboard + Edge Agent giả lập)
make run-demo
```
*Truy cập Web Dashboard tại: http://localhost:3000*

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

## 🧠 Kiến trúc Cốt lõi (4-Tier Architecture)

RoadWatch Copilot vận hành dựa trên kiến trúc 4 tầng tối ưu hóa cho thiết bị biên (Edge Device):
1. **Tầng 1 - Unified Perception Engine:** Xử lý bằng GPU (TensorRT FP16) trích xuất đặc trưng hình ảnh (Box 2D, Depth Z, Lane Line) siêu tốc.
2. **Tầng 2 - Kinematics Engine:** Xử lý bằng CPU (C++) đa mục tiêu, theo dõi quỹ đạo, định lượng Time-to-Collision (TTC) và Cut-in.
3. **Tầng 3 - Priority & Decision Matrix:** Rule-based logic cấp thấp đưa ra quyết định cảnh báo khẩn cấp (FCW) tức thì (0ms).
4. **Tầng 4 - Asynchronous SLM:** Chạy ngầm phi tuyến tính phân tích ngữ cảnh động, cập nhật ngưỡng TTC và phát thanh TTS cảnh báo sớm.

👉 **[Xem chi tiết Thiết kế Kiến trúc](docs/ARCHITECTURE.md)**

---

## 📁 Cấu trúc dự án

```text
RoadWatch-Copilot/
├── docs/                 # Tài liệu dự án (PRD, Architecture, Wireframe)
├── edge_agent/           # [PHẦN 1] Code Edge AI Inference (YOLO, ONNX, OpenCV)
├── training/             # [PHẦN 2] Môi trường Training Model GPU độc lập
├── web_demo/             # [PHẦN 3] Web Dashboard
│   ├── backend/          # FastAPI Backend
│   └── frontend/         # React SPA (Vite)
├── docker-compose.yml    # Mô phỏng triển khai toàn bộ hệ thống
└── Makefile              # Các lệnh tự động hóa
```

---

## 🛠 Tech Stack

| Component | Technology |
|-----------|------------|
| **AI/CV Models** | YOLOv8-nano, ByteTrack, Ultra-Fast Lane Detection |
| **Inference/Edge** | ONNX Runtime, TensorRT (FP16/INT8), Python |
| **Backend (Web)** | FastAPI, Uvicorn, WebSockets |
| **Frontend (Web)**| React, TypeScript, Vite |
| **Voice/TTS** | Piper TTS (Tiếng Việt Offline) |
| **DevOps** | Docker, Docker Compose, GitHub Actions |

---

## 📋 10 Deliverables cho Demo Day

| # | Deliverable | File vị trí | Template có sẵn |
|---|-------------|-------------|:---:|
| 1 | Source Code | `edge_agent/`, `training/`, `web_demo/` | ✅ |
| 2 | README.md | [README.md](README.md) (Boilerplate cũ ở `docs/archive/`) | ✅ |
| 3 | Architecture Diagram | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | ✅ |
| 4 | AI Logs | Auto AI Usage Logging + auto-submit khi push | ✅ |
| 5 | Live URL | [Cloud Run: c3-app-162](https://c3-app-162-ivo7erh2oq-as.a.run.app) | ✅ |
| 6 | Video Demo | `presentation/` | 📝 |
| 7 | Pitch Deck | `presentation/` | 📝 |
| 8 | Development Journal | [docs/JOURNAL.md](docs/JOURNAL.md) | ✅ |
| 9 | Worklog | [docs/WORKLOG.md](docs/WORKLOG.md) | ✅ |
| 10 | Evaluation Evidence | `eval/` | 📝 |

---

## 📊 AI Usage Logging (Yêu cầu BTC)

Template đã tích hợp sẵn auto-logging hooks cho 6 AI tools:

| Tool | Cơ chế | Config |
|------|--------|--------|
| Claude Code | `.claude/settings.json` hooks | Tự động |
| Cursor | `.cursor/hooks.json` | Tự động |
| OpenAI Codex CLI | `.codex/hooks.json` | Tự động |
| Gemini CLI | `.gemini/settings.json` | Tự động |
| GitHub Copilot | `.github/hooks/hooks.json` | Tự động |
| Antigravity IDE | Pre-push scan transcript | Tự động trên `git push` |

Tất cả prompts và tool calls được log vào `.ai-log/session.jsonl` và tự động submit lên grading server mỗi khi `git push`.

**ChatGPT / web tools khác** — log thủ công:
```bash
bash scripts/_pyrun.sh scripts/log_manual.py --tool chatgpt --prompt "What you asked"
```

> ⚠️ Chạy `bash scripts/setup_hooks.sh` một lần sau khi clone để cài pre-push hook.

---

## 📖 Đọc Technical Guidebook (Của BTC)

**Online (khuyến nghị):** [phoenix.note.transformerlabs.ai/technical-book](https://phoenix.note.transformerlabs.ai/technical-book)
Đăng nhập bằng GitHub (cùng account đã được BTC mời vào org `AI20K-Build-Cohort-2`).
