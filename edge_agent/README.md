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

### 4. Chạy Multi-Object Data Association (Tầng 1 → Tầng 2)

Đọc chuỗi frame đầu ra Tầng 1 và gán `track_id` bằng hai lượt matching kiểu ByteTrack, Hungarian assignment và Kalman motion prediction:

```bash
python -m edge_agent.src.Layer2.iou_tracker \
  --input data/mock/L1_out_scenario_approaching_car.json \
  --output data/mock/L1_out_scenario_approaching_car_tracked.json \
  --iou-threshold 0.5 \
  --high-confidence-threshold 0.6 \
  --low-confidence-threshold 0.1 \
  --max-age 30
```

Detection confidence cao được match trước và có thể tạo track mới. Detection confidence thấp chỉ được dùng để duy trì track cũ. Track đi qua vòng đời `active → lost → removed`: Kalman tiếp tục dự đoán bbox khi `lost`, khôi phục `active` nếu match lại trong `max-age` frame, và xóa sau frame mất dấu thứ `max-age + 1`. Output giữ nguyên metadata, ngữ cảnh, làn đường và thay `objects` bằng `tracked_objects`.
