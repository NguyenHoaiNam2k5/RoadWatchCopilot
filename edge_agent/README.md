# 📷 Edge Agent (Inference Core)

Đây là thành phần cốt lõi của RoadWatch Copilot, chịu trách nhiệm xử lý thị giác máy tính và phát cảnh báo âm thanh. Module này được thiết kế để chạy 100% offline trên thiết bị biên Jetson Orin Nano.

## 🎯 Kiến trúc Pipeline (4 Tầng)
- **Tầng 1 (Unified Perception Engine):** GPU/TensorRT trích xuất đặc trưng hình ảnh (Box 2D, Depth Z, Lane Line) siêu tốc.
- **Tầng 2 (Kinematics Engine):** Xử lý động học đa mục tiêu (ByteTrack), tính toán TTC và lấn làn (Cut-in) bằng C++ trên CPU.
- **Tầng 3 (Priority & Decision Matrix):** Đưa ra quyết định cảnh báo khẩn cấp (FCW) dựa trên Rule-based với độ trễ 0ms.
- **Tầng 4 (Asynchronous SLM):** Luồng event bất đồng bộ diễn đạt cảnh báo tiếng Việt đã được rule engine cho phép; mọi output đi qua Guard trước Piper TTS.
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

Smoke Piper native trên host sau khi cài `pip install piper-tts`; `piper` là CLI/runtime,
còn `.onnx` và `.onnx.json` chỉ là dữ liệu voice:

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

## Layer 4 — Phase 4 end-to-end

### Fake end-to-end

Lệnh này không gọi mạng, không cần model/voice/loa và phải báo `150` frame,
`1` alert, `1` critical transition:

```bash
python -m edge_agent.src.main --log-level WARNING replay \
  --mock data/mock/L3_out_scenario_decision.json \
  --no-realtime \
  --backend fake \
  --tts fake \
  --output-dir edge_agent/artifacts/layer4
```

Wrapper tương đương:

```bash
python -m edge_agent.scripts.run_l4_mock --no-realtime
```

### Docker CPU local với llama.cpp

1. Copy file cấu hình mẫu và sửa đường dẫn/tên model:

   ```bash
   cp edge_agent/.env.layer4.example edge_agent/.env.layer4
   ```

2. Đặt GGUF đã tải thủ công vào `L4_MODEL_DIR`. Không bake model vào image.
3. Pull/build khi còn mạng:

   ```bash
   docker compose \
     --env-file edge_agent/.env.layer4 \
     -f edge_agent/docker-compose.layer4.yml \
     pull llama

   docker compose \
     --env-file edge_agent/.env.layer4 \
     -f edge_agent/docker-compose.layer4.yml \
     build edge-agent
   ```

4. Chạy replay qua local llama-server:

   ```bash
   docker compose \
     --env-file edge_agent/.env.layer4 \
     -f edge_agent/docker-compose.layer4.yml \
     up --abort-on-container-exit --exit-code-from edge-agent
   ```

Compose dùng network `internal: true`; llama-server không publish port ra host. Image
CPU được pin tại `server-b10156`. Nếu chủ động nâng version, phải chạy lại SLM smoke
và token-count test.

### Piper trong Docker

Docker image đã cài `piper-tts`, package này cung cấp CLI tại
`/usr/local/bin/piper`. Chỉ cần pre-stage model `.onnx` và config `.onnx.json`
trong `L4_PIPER_DIR`, sau đó đặt:

```text
L4_TTS_BACKEND=piper
L4_PIPER_BIN=/usr/local/bin/piper
L4_PIPER_MODEL=vi_VN-vais1000-medium.onnx
L4_PIPER_CONFIG=vi_VN-vais1000-medium.onnx.json
```

Container chỉ sinh WAV vào `L4_OUTPUT_DIR`; nghe loa và manual interrupt phải chạy
trên host có audio device.

### Offline validation

Sau khi image/model/voice đã có local, ngắt hoặc chặn outbound network rồi chạy:

```bash
docker compose \
  --env-file edge_agent/.env.layer4 \
  -f edge_agent/docker-compose.layer4.yml \
  up --no-build --pull never --abort-on-container-exit --exit-code-from edge-agent
```

Xác nhận log có raw SLM output, Guard decision và final text riêng biệt; không có
request tới cloud. Docker CPU chỉ chứng minh tích hợp chức năng, không chứng minh
hiệu năng Jetson/AWS.

### Manual acceptance còn phải làm trên máy thật

- Nghe năm golden phrase từ `tts-smoke`.
- Chạy WAV khoảng 10 giây và interrupt ở giây 2, lặp năm lần.
- Xác nhận voice cũ không resume sau unmute và không overlap urgent audio.
- Chạy ít nhất 10 generation FCW/LDW/Cut-in, lưu raw output, Guard decision và final text.
- Không dùng kết quả này để tuyên bố latency P95, chất lượng tổng thể hoặc chứng nhận ADAS.
