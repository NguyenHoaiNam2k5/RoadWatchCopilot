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

### 4. Chạy toàn bộ pipeline Tầng 2

Các lệnh dưới đây được chạy từ thư mục gốc repository, tức thư mục chứa `edge_agent/` và `data/`.

Pipeline Tầng 2 hiện gồm bốn bước:

```text
L1 Perception JSON
        ↓
Object Tracking (track_id)
        ↓
Momentum Calculator (V_rel)
        ↓
Cut-in Detector (Lane Assignment, Vx, TLC)
        ↓
Collision Risk Estimator (TTC, Hazard Level, FCW)
        ↓
L2_out JSON đã validate bằng Pydantic
```

Các bước được nối trực tiếp trong RAM bởi `layer2_pipeline.py`. Mặc định chỉ có file được truyền qua `--output` được ghi xuống ổ đĩa:

```powershell
python -m edge_agent.src.Layer2.layer2_pipeline `
  --input data/mock/L1_out_scenario_approaching_car.json `
  --output data/mock/L2_out_scenario_approaching_car.json
```

Chạy với đầy đủ tham số hiệu chỉnh:

```powershell
python -m edge_agent.src.Layer2.layer2_pipeline `
  --input data/mock/L1_out_scenario_approaching_car.json `
  --output data/mock/L2_out_scenario_approaching_car.json `
  --iou-threshold 0.5 `
  --high-confidence-threshold 0.6 `
  --low-confidence-threshold 0.1 `
  --max-age 30 `
  --depth-measurement-std 0.5 `
  --depth-acceleration-std 2.0 `
  --tlc-warning-seconds 1.5 `
  --lateral-velocity-smoothing 0.3 `
  --max-abs-lateral-velocity 2000 `
  --acceleration-smoothing 0.2 `
  --max-abs-acceleration 20
```

Thêm `--quiet` để tắt các dòng `COLLISION WARNING`. Dùng `--help` để xem toàn bộ tùy chọn:

```powershell
python -m edge_agent.src.Layer2.layer2_pipeline --help
```

#### Chạy riêng Object Tracking khi debug

```powershell
python -m edge_agent.src.Layer2.iou_tracker `
  --input data/mock/L1_out_scenario_approaching_car.json `
  --output data/mock/L1_out_scenario_approaching_car_tracked.json `
  --iou-threshold 0.5 `
  --high-confidence-threshold 0.6 `
  --low-confidence-threshold 0.1 `
  --max-age 30
```

Output của bước này bổ sung `track_id` và đổi mảng `objects` thành `tracked_objects`.

#### Chạy riêng Momentum Calculator khi debug

```powershell
python -m edge_agent.src.Layer2.momentum_calculator `
  --input data/mock/L1_out_scenario_approaching_car_tracked.json `
  --output data/mock/L2_momentum_intermediate.json
```

Module sử dụng Kalman Filter theo từng `track_id` để lọc Depth Z và tính:

- `relative_velocity_z`: vận tốc tương đối đã lọc, đơn vị m/s; giá trị âm nghĩa là đang tiến lại gần.
- Vận tốc ở lần xuất hiện đầu tiên của mỗi track bằng `0.0` vì chưa đủ hai mẫu.

Xuất biểu đồ so sánh vận tốc đạo hàm thô và vận tốc Kalman:

```powershell
python -m edge_agent.src.Layer2.momentum_calculator `
  --input data/mock/L1_out_scenario_approaching_car_tracked.json `
  --output data/mock/L2_momentum_intermediate.json `
  --plot-output data/mock/relative_velocity_z.png
```

#### Chạy riêng Lane Assignment và Predictive Cut-in khi debug

```powershell
python -m edge_agent.src.Layer2.cut_in_detector `
  --input data/mock/L2_momentum_intermediate.json `
  --output data/mock/L2_kinematics_intermediate.json `
  --tlc-warning-seconds 1.5 `
  --lateral-velocity-smoothing 0.3 `
  --max-abs-lateral-velocity 2000
```

Module lấy tâm đáy bbox làm footprint, kiểm tra Point-in-Polygon với Ego Lane và bổ sung:

- `lateral_velocity_x`: vận tốc ngang đã làm mượt, đơn vị pixel/giây.
- `tlc`: Time To Line Crossing, đơn vị giây; `99.9` nghĩa là không tiến về lane line.
- `is_predictive_cut_in`: `true` khi xe còn ở ngoài lane nhưng `TLC < 1.5s`.
- `is_cut_in`: cờ tổng hợp, bật khi predictive cut-in hoặc xảy ra giao cắt thực tế.

`--lateral-velocity-smoothing` là hệ số EMA trong khoảng `(0, 1]`. Giá trị thấp làm đường vận tốc mượt hơn nhưng phản ứng chậm hơn. `--max-abs-lateral-velocity` giới hạn spike vận tốc ngang do detection hoặc tracking bị nhiễu.

#### Chạy riêng Kinematic TTC và Hazard Level khi debug

```powershell
python -m edge_agent.src.Layer2.collision_risk_estimator `
  --input data/mock/L2_kinematics_intermediate.json `
  --output data/mock/L2_out_scenario_approaching_car.json `
  --acceleration-smoothing 0.2 `
  --max-abs-acceleration 20
```

Risk Estimator ước lượng gia tốc tương đối và giải phương trình:

```text
Z + V_rel × t + 0.5 × A_rel × t² = 0
```

Nếu gia tốc gần bằng zero, module tự quay về TTC hằng số `Z / |V_rel|`. Nếu phương trình không có nghiệm va chạm vật lý không âm, TTC nhận giá trị `99.9`.

Phân loại hazard:

| Điều kiện            | `hazard_level` |
| -------------------- | -------------- |
| `TTC <= 1.0s`        | `critical`     |
| `1.0s < TTC <= 2.5s` | `warning`      |
| `TTC > 2.5s`         | `safe`         |

Khi TTC thực tế nhỏ hơn `1.0s`, module in `COLLISION WARNING` ra console. Thêm `--quiet` nếu không muốn in từng cảnh báo.

Output cuối có dạng:

```json
{
  "track_id": 1,
  "depth_z": 10.0,
  "kinematics": {
    "relative_velocity_z": -10.0,
    "relative_acceleration_z": -0.5,
    "ttc": 0.98,
    "lateral_velocity_x": 0.0,
    "tlc": 99.9,
    "is_predictive_cut_in": false,
    "is_cut_in": false,
    "hazard_level": "critical"
  }
}
```

### 6. Chạy kịch bản mock Cut-in

Sinh file `data/mock/L1_out_scenario_cut_in.json`:

```powershell
python -m tools.mock_generator.generate_cut_in_data `
  --output data/mock/L1_out_scenario_cut_in.json
```

Chạy toàn bộ pipeline và chỉ ghi một file kết quả cuối:

```powershell
python -m edge_agent.src.Layer2.layer2_pipeline `
  --input data/mock/L1_out_scenario_cut_in.json `
  --output data/mock/L2_out_scenario_cut_in.json
```

Với mock mặc định, module giữ `track_id=1`, phát cảnh báo predictive cut-in trước khi xe vào lane và phát hiện giao cắt hình học tại frame 26.

### 7. Chạy kiểm thử Tầng 2

Chạy toàn bộ test Tracking, Momentum, TTC và Cut-in:

```powershell
python -m pytest edge_agent/tests/Layer2 -q
```

Chạy riêng từng module:

```powershell
python -m pytest edge_agent/tests/Layer2/test_iou_tracker.py -q
python -m pytest edge_agent/tests/Layer2/test_momentum_calculator.py -q
python -m pytest edge_agent/tests/Layer2/test_cut_in_detector.py -q
python -m pytest edge_agent/tests/Layer2/test_collision_risk_estimator.py -q
python -m pytest edge_agent/tests/Layer2/test_layer2_pipeline.py -q
```

### 8. Lưu ý dữ liệu

- Cut-in Detector phải nhận dữ liệu đã qua Object Tracking vì cần lịch sử ổn định theo `track_id`.
- Lane line phải phủ dải tọa độ Y chứa tâm đáy bbox. Nếu bbox ở `Y=300` nhưng lane line chỉ tồn tại ở `Y=600–720`, xe sẽ được phân loại ngoài vùng Ego Lane.
- Không dùng `raw_velocity_z` để tính TTC. Risk Estimator sử dụng `relative_velocity_z` đã lọc Kalman.
- `lateral_velocity_x` đang ở đơn vị pixel/giây. Khi tích hợp camera thật, nên dùng camera calibration hoặc homography nếu cần vận tốc ngang theo mét/giây.
- `layer2_pipeline.py` giữ các payload Tracking, Momentum và Cut-in trong RAM; chỉ `L2_out` cuối cùng được ghi xuống ổ đĩa.
- Các file trong `data/mock/` là output chạy thử và có thể đang bị `.gitignore` bỏ qua.

