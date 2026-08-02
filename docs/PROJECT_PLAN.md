# 🗺️ Kế Hoạch Thực Hiện MVP (Sprint 2 Ngày)

Dưới đây là sơ đồ tư duy phân bổ các module chức năng cốt lõi (dựa trên danh sách yêu cầu) để team có thể ra mắt phiên bản MVP đầu tiên chỉ trong 1-2 ngày tới.

```mermaid
mindmap
  root((RoadWatch<br/>MVP 2 Ngày))
    Ngày 1: Perception (Thị Giác Máy Tính)
      1. Nhận diện vật thể
        Sử dụng YOLOv8
        Detect ô tô, xe máy, người
      5. Nhận diện biển báo
        Detect vị trí biển báo giao thông
      2. Đọc biển báo
        Phân loại biển báo (Tốc độ, Cấm)
      4. Đo khoảng cách
        Ước lượng khoảng cách từ BBox
        Tính toán nguy cơ va chạm (TTC)
    Ngày 2: Logic & Action (Xử lý & Cảnh báo)
      6. Dự đoán quỹ đạo (Khuất tầm nhìn)
        Theo dõi xe ô tô cắt ngang
        Ngoại suy hướng đi khi bị che khuất
      3. Piper TTS Tiếng Việt
        Tích hợp thư viện Piper offline
        Phát cảnh báo giọng nói tự nhiên
      Tích Hợp Hệ Thống
        Đẩy dữ liệu qua WebSockets
        Hiển thị lên Web Dashboard HUD
```

### 📋 Danh sách Module cần thực hiện (Checklist)
- [ ] **1. Nhận diện vật thể:** Tích hợp YOLOv8 chạy trên ONNX Runtime.
- [ ] **2. Đọc biển báo:** Sử dụng OCR hoặc model classification nhỏ để đọc số/ý nghĩa biển báo.
- [ ] **3. Piper TTS cảnh báo tiếng Việt:** Viết hàm nhận text và phát ra loa máy tính.
- [ ] **4. Đo khoảng cách:** Dùng thuật toán tam giác đồng dạng (camera calibration) hoặc Depth heuristic.
- [ ] **5. Nhận diện biển báo:** Train thêm class biển báo vào YOLO.
- [ ] **6. Dự đoán xe ô tô cắt ngang bị khuất:** Dùng ByteTrack kết hợp Kalman Filter để giữ track ID và dự đoán vận tốc/hướng đi ngay cả khi xe mất hình trong vài frame.
