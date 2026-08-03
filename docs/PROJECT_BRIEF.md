# RoadWatch Copilot - Gate 1 Submission

## 1. Tóm tắt Dự án (Executive Summary)
- **Vấn đề cốt lõi:** Giao thông hỗn hợp phức tạp tại Việt Nam đòi hỏi tài xế xử lý nhiều thông tin cùng lúc. Các hệ thống ADAS hiện tại thường gây nhiễu bằng âm thanh "bíp" rời rạc, làm tăng tải nhận thức (alert fatigue) và dễ mất kết nối khi phụ thuộc Cloud.
- **Giải pháp (RoadWatch Copilot):** Trợ lý cảnh báo ADAS đa phương thức hoạt động 100% offline trên thiết bị biên (Jetson Orin Nano). Hệ thống phân tích luồng video thời gian thực, tổng hợp ngữ cảnh rủi ro (va chạm, lệch làn, tốc độ) và phát **cảnh báo giọng nói tiếng Việt tự nhiên, chính xác vị trí** (VD: *"Xe máy cắt ngang bên phải, giảm tốc"*). 
- **Đối tượng:** Tài xế mới, tài xế lái xe công nghệ/đường dài và các hệ thống quản lý đội xe (Fleet Management).

## 2. Kiến trúc & Công nghệ (Tech Stack)
- **AI/CV Models:** YOLOv8-nano/YOLOv10-nano (Object), ByteTrack (Tracking), Ultra-Fast Lane Detection, OCR (Traffic Signs).
- **Inference & Edge:** ONNX Runtime, TensorRT (FP16/INT8), triển khai trên kiến trúc ARM64 của Jetson Orin Nano.
- **Logic & Cảnh báo:** TTC Estimation, Priority Rule Engine, Piper TTS (Giọng nói Tiếng Việt Offline).
- **Web Dashboard:** React, TypeScript, Vite (Frontend SPA xử lý Real-time), FastAPI & WebSockets (Backend).

## 3. Wireframe & UI Flow
**Link thiết kế:**
- Prototype HTML tương tác: [docs/interactive_wireframe.html](docs/interactive_wireframe.html)

**Thiết kế Giao diện (Màn hình All-in-One Dashboard):**
Hệ thống sử dụng duy nhất một màn hình chia làm 2 nửa để giám sát trực quan:
1. **Nửa Trái (Driver HUD):** Phát luồng video trực tiếp từ camera; Overlay Bounding Box, vạch kẻ đường, biển báo và hiển thị Banner cảnh báo ưu tiên cao nhất.
2. **Nửa Phải (AI Event Log):** Luồng stream dữ liệu thời gian thực (YOLO, Tracker, Risk Engine, TTS) giúp kỹ sư ADAS giám sát toàn bộ quá trình ra quyết định của AI và theo dõi các metrics (FPS, Latency, TTC).

## 4. GitHub Repo & AI Log
- **Link Repo:** [Repository GitHub Team P-162](https://github.com/AI20K-Build-Cohort-2/team-p-162) *(Cập nhật link thực tế)*
- **Trạng thái AI Log:** Đã thiết lập thành công. (Hooks ghi nhận log tại thư mục `.ai-log/`).
