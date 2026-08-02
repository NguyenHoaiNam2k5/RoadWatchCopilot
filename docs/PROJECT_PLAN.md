# 🗺️ Kế Hoạch Thực Hiện Dự Án (Roadmap)

Kế hoạch 6 tuần cho dự án **RoadWatch Copilot**, được biểu diễn dưới dạng sơ đồ tư duy (Mindmap).

```mermaid
mindmap
  root((RoadWatch<br/>Copilot))
    Phase 1: Nền Tảng (Tuần 1-2)
      Thiết lập Dự Án
        Monorepo Structure
        Git, CI/CD, Hooks
      AI Training
        Thu thập Dataset Giao thông VN
        Train YOLOv8-nano (GPU)
        Export sang ONNX/TensorRT
    Phase 2: Edge Agent (Tuần 3-4)
      Xử lý Thị Giác
        OpenCV Video Stream
        Nhận diện & Theo dõi (ByteTrack)
      Logic Cốt Lõi
        Thuật toán TTC (Va chạm)
        Nhận diện lệch làn (LDW)
        Lọc nhiễu cảnh báo (Alert Fusion)
      Giọng Nói (TTS)
        Tích hợp Piper TTS Tiếng Việt
    Phase 3: Web Dashboard (Tuần 5)
      FastAPI Backend
        Thiết lập WebSockets
        Quản lý Data Models
      React Frontend (Vite)
        Vẽ giao diện HUD
        Render log AI theo thời gian thực
    Phase 4: Hoàn Thiện (Tuần 6)
      Tích Hợp
        Nối Edge Agent và Web Dashboard
        Đóng gói Docker Compose
      Đánh Giá (Evaluation)
        Test trên video ban đêm/mưa
        Tối ưu hóa FPS (>30fps)
      Demo Day
        Quay Video Demo
        Chuẩn bị Pitch Deck
```
