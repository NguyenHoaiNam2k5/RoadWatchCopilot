# 📷 Edge Agent (Inference Core)

Đây là thành phần cốt lõi của RoadWatch Copilot, chịu trách nhiệm xử lý thị giác máy tính và phát cảnh báo âm thanh. Module này được thiết kế để chạy 100% offline trên thiết bị biên Jetson Orin Nano.

## 🎯 Kiến trúc Pipeline (4 Tầng)
- **Tầng 1 (Unified Perception Engine):** GPU/TensorRT trích xuất đặc trưng hình ảnh (Box 2D, Depth Z, Lane Line) siêu tốc.
- **Tầng 2 (Kinematics Engine):** Xử lý động học đa mục tiêu (ByteTrack), tính toán TTC và lấn làn (Cut-in) bằng C++ trên CPU.
- **Tầng 3 (Priority & Decision Matrix):** Đưa ra quyết định cảnh báo khẩn cấp (FCW) dựa trên Rule-based với độ trễ 0ms.
- **Tầng 4 (Asynchronous SLM):** Luồng chạy ngầm phân tích ngữ cảnh, điều chỉnh ngưỡng tự động và cảnh báo bằng tiếng Việt (Piper TTS).
- **Hệ thống truyền dẫn:** Gửi luồng dữ liệu theo thời gian thực (WebSockets) về Backend để hiển thị Dashboard.

## ⚙️ Hướng dẫn cài đặt & Chạy (Local)

### 1. Cài đặt thư viện
Yêu cầu Python 3.10+. Khuyến nghị sử dụng môi trường ảo (virtual environment).
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Tải Models
Mô hình AI rất lớn nên không được lưu trên GitHub.
1. Truy cập **Google Drive Dự Án** (link tại README gốc).
2. Tải file `yolov8n-roadwatch.onnx`.
3. Đặt file vào thư mục: `edge_agent/models/`

### 3. Chạy Inference
Khởi động Agent với Video giả lập hoặc Camera thực tế:

```bash
# Chạy giả lập với video test (demo cho BTC)
python main.py --source test_video.mp4

# Chạy thực tế bằng Camera máy tính (ID: 0)
python main.py --source 0
```

## Layer 4 — Phase 1–3

Chạy từ thư mục gốc repository. Test mặc định chỉ dùng backend fake và không
cần model, mạng hoặc thiết bị âm thanh:

```bash
python -m pytest edge_agent/tests/layer4 -v
python -m edge_agent.scripts.run_slm_smoke --backend fake
python -m edge_agent.scripts.run_tts_smoke --backend fake --output-dir edge_agent/artifacts/layer4
```

Smoke local `llama-server` đã khởi động sẵn (không tải model tự động):

```bash
python -m edge_agent.scripts.run_slm_smoke \
  --backend llama_server \
  --base-url http://127.0.0.1:8080 \
  --model local
```

Smoke Piper với binary/model/config đã pre-stage ngoài Git:

```bash
python -m edge_agent.scripts.run_tts_smoke \
  --backend piper \
  --piper-bin /path/to/piper \
  --piper-model /path/to/vi_VN-voice.onnx \
  --piper-config /path/to/vi_VN-voice.onnx.json \
  --output-dir edge_agent/artifacts/layer4
```

Manual interrupt với WAV dài và player có thể dừng được:

```bash
python -m edge_agent.scripts.run_interrupt_demo \
  --wav /path/to/long-warning.wav \
  --interrupt-after 2 \
  --player-command ffplay -nodisp -autoexit "{path}"
```

Model GGUF, Piper voice và WAV sinh ra là artifact local, không commit vào Git.
