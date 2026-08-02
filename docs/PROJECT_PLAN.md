# 🗺️ Kế Hoạch Thực Hiện (Product Roadmap)

Lộ trình phát triển dự án được chia thành các phiên bản (Version) rành mạch. **Phiên bản MVP (2 ngày tới) sẽ dồn toàn lực 100% để làm thật tốt Module 1 (Nhận diện vật thể)**. Tất cả các tính năng khác sẽ được đưa vào các phiên bản tiếp theo để đảm bảo tiến độ không bị chậm trễ.

```mermaid
mindmap
  root((RoadWatch<br/>Roadmap))
    MVP (Sprint 2 Ngày)
      Module 1: Nhận diện vật thể
        Dựng luồng Camera/Video (OpenCV)
        Chạy model AI (YOLOv8)
        Bắt chính xác Ô tô, Xe máy, Người
        Show kết quả mượt mà lên Web
    Version 2 (Tương lai gần)
      Module 4: Đo khoảng cách
        Ước lượng chiều sâu qua Tọa độ
        Tính toán rủi ro va chạm (TTC)
      Module 3: Giọng nói (TTS)
        Cài đặt Piper TTS
        Phát âm thanh cảnh báo bằng Tiếng Việt
    Version 3 (Nâng cao)
      Module 6: Dự đoán quỹ đạo
        Chạy thuật toán Tracking (ByteTrack)
        Giải quyết bài toán xe cắt ngang bị khuất
      Module 2 & 5: Xử lý Biển báo
        Detect vị trí biển báo
        Phân loại và đọc ý nghĩa biển báo
```

### 📋 Checklist Thực thi MVP 2 Ngày (Module 1)
- [ ] Khởi tạo thư mục `edge_agent`.
- [ ] Viết script OpenCV đọc luồng video từ webcam hoặc file `.mp4`.
- [ ] Tải mô hình YOLOv8 chuẩn và tích hợp vào code bằng ONNX Runtime.
- [ ] Vẽ các ô vuông (Bounding Box) bao quanh các xe và người nhận diện được trên mỗi khung hình.
- [ ] (Tùy chọn) Truyền khung hình đã vẽ lên giao diện Web Dashboard bằng WebSockets để demo.
