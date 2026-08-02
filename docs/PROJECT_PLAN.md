# 🗺️ Kế Hoạch Thực Hiện (Product Roadmap)

Lộ trình phát triển dự án được chia thành các phiên bản (Version) rành mạch. **Phiên bản MVP (2 ngày tới) sẽ dồn toàn lực 100% để làm thật tốt Module 1 (Nhận diện vật thể)**. Tất cả các tính năng khác sẽ được đưa vào các phiên bản tiếp theo để đảm bảo tiến độ không bị chậm trễ.

```mermaid
mindmap
  root((RoadWatch<br/>Roadmap))
    Phase 0 - Research
      Tech Stack Selection
        Đánh giá các Model AI (YOLO vs MobileNet...)
        Lựa chọn thư viện xử lý ảnh & TTS
    MVP - Sprint 2 Ngày
      Module 1: Nhận diện vật thể
        Dựng luồng Camera/Video
        Tích hợp Model AI Nhận diện
        Bắt chính xác Ô tô, Xe máy, Người
        Show kết quả mượt mà lên Web
    Version 2 - Tương lai gần
      Module 4: Đo khoảng cách
        Ước lượng chiều sâu qua Tọa độ
        Tính toán rủi ro va chạm - TTC
      Module 3: Giọng nói - TTS
        Cài đặt Engine TTS Offline
        Phát âm thanh cảnh báo bằng Tiếng Việt
    Version 3 - Nâng cao
      Module 6: Dự đoán quỹ đạo
        Chạy thuật toán Tracking
        Giải quyết bài toán xe cắt ngang bị khuất
      Module 2 & 5: Xử lý Biển báo
        Detect vị trí biển báo
        Phân loại và đọc ý nghĩa biển báo
      Module 7: Cảnh báo Lệch làn - LDW
        Nhận diện vạch kẻ đường
        Cảnh báo khi xe có dấu hiệu đè vạch
```

---

## 🎯 OKR & KPI (Chỉ số đo lường thành công)
Một dự án AI chuyên nghiệp không thể thiếu các con số để nghiệm thu. Khác với Web/App thông thường, AI phải đo bằng độ chính xác và hiệu năng:

**1. Về Độ chính xác mô hình (Accuracy):**
- **mAP@50 (Mean Average Precision):** Đạt tối thiểu **85%** trên tập Test (đặc biệt với `car` và `motorcycle`).
- **False Positive Rate (Tỉ lệ báo động giả):** Dưới **5%**. Nếu AI cảnh báo sai quá nhiều, tài xế sẽ bực mình và tắt hệ thống.

**2. Về Hiệu năng vận hành (Edge Performance):**
- **FPS (Frames Per Second):** Duy trì **> 25 FPS** để đảm bảo xử lý thời gian thực (Real-time). Dưới mức này hình ảnh sẽ bị giật.
- **System Latency (Độ trễ toàn hệ thống):** Thời gian từ lúc Camera thấy chướng ngại vật đến khi loa phát ra tiếng cảnh báo phải **< 200ms**.

## 📊 Chiến lược Dữ liệu (Data Strategy)
Mô hình AI chỉ thông minh bằng chính dữ liệu dạy nó.
- **Phân bổ Dataset:** Không dùng data hoàn hảo. Phải thu thập theo tỉ lệ thực tế: 60% Ban ngày, 20% Ban đêm, 20% Thời tiết xấu (Mưa/Sương mù).
- **Local Context:** Sử dụng video từ camera hành trình đường phố Việt Nam (đặc sản "ninja lead", xe máy tạt đầu) thay vì dùng dataset nước ngoài.
- **Active Learning:** Thiết lập cơ chế tự động lưu lại các khung hình mà AI "không chắc chắn" (Confidence score < 0.4) để team gán nhãn lại vào version sau.

## ⚙️ Chiến thuật Triển khai (MLOps & Release)
- **Đối với MVP:** Châm ngôn là "Done is better than perfect". Chạy AI bằng `Inference Runtime cơ bản (CPU)` để ra sản phẩm test luồng data ngay. Chấp nhận nợ kỹ thuật (Technical Debt).
- **Đối với Version 2:** Refactor lại code, áp dụng Design Pattern cho luồng Cảnh báo. Cấu hình lại Model bằng `Hardware Acceleration (GPU/NPU)` để bứt tốc FPS.
- **Đối với Version 3:** Đóng gói toàn bộ hệ thống bằng **Công cụ Containerization** để đảm bảo máy nào mang ra test cũng chạy được y hệt nhau.

---

### 📋 Checklist Thực thi MVP 2 Ngày (Module 1 - Cốt lõi)
- [ ] **Task 0 (R&D):** Đánh giá và chốt danh sách công nghệ (Model AI, Thư viện xử lý ảnh, Framework Web).
- [ ] Khởi tạo thư mục `edge_agent`.
- [ ] Viết script xử lý ảnh để đọc luồng video từ webcam hoặc file `.mp4`.
- [ ] Tích hợp mô hình AI đã chọn vào hệ thống để chạy phân tích.
- [ ] Vẽ các ô vuông (Bounding Box) bao quanh các xe và người nhận diện được trên mỗi khung hình.
- [ ] (Tùy chọn) Truyền khung hình đã vẽ lên giao diện Web Dashboard bằng WebSockets để demo.

