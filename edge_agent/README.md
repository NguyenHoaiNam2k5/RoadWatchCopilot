# 📷 Edge Agent (Inference Core)

Đây là thành phần cốt lõi của RoadWatch Copilot, chịu trách nhiệm xử lý thị giác máy tính và phát cảnh báo âm thanh. Module này được thiết kế để chạy 100% offline trên thiết bị biên (Edge Device) như NVIDIA Jetson, Laptop/PC, hoặc mini-PC trên xe.

## 🎯 Chức năng chính
- Xử lý luồng Video/Camera theo thời gian thực (OpenCV).
- Nhận diện đối tượng (YOLO) & Theo dõi quỹ đạo (ByteTrack).
- Tính toán nguy cơ va chạm (Time-to-Collision - TTC).
- Lọc nhiễu cảnh báo (Alert Fusion Engine).
- Xuất âm thanh cảnh báo bằng giọng nói tiếng Việt (Piper TTS).
- Gửi luồng dữ liệu theo thời gian thực (WebSockets) về Backend để hiển thị Dashboard.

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
