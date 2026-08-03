# 🗺️ Kế Hoạch Thực Hiện (Product Roadmap)

Lộ trình phát triển dự án được tổ chức theo các Cấp độ (Levels) từ cơ bản đến nâng cao. **Cấp độ 1 (Nhận thức cơ bản) sẽ được ưu tiên phát triển trước**, tạo nền tảng vững chắc cho các tính năng nhận thức và suy luận phức tạp hơn ở các cấp độ tiếp theo.

```mermaid
mindmap
  root((RoadWatch<br/>Roadmap))
    Cấp độ 1: Nhận thức cơ bản
      Nhận diện chướng ngại vật 2D
      Nhận diện vạch kẻ đường cơ bản
      Nhận diện vùng cấm/vùng an toàn
    Cấp độ 2: Đo lường & Trích xuất thông tin
      Ước lượng chiều sâu qua hình ảnh 2D
      Đọc biển báo giao thông TSR
      Cảnh báo va chạm phía trước FCW tĩnh
    Cấp độ 3: Nhận thức theo thời gian & Động lượng
      Theo dõi đa mục tiêu thời gian thực
      Tính toán Thời gian va chạm TTC
      Nhận diện hành vi Tạt đầu
    Cấp độ 4: Hợp nhất ngữ cảnh & Lọc nhiễu UX
      Đàn áp báo động giả
      Ma trận Ưu tiên Cảnh báo
      Tạo câu cảnh báo Tiếng Việt động
    Cấp độ 5: Suy luận Ngữ cảnh Zero-shot
      Tích hợp SLM cục bộ
      Thích ứng Môi trường Động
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
- **Đối với Cấp độ 1:** Châm ngôn là "Done is better than perfect". Chạy AI bằng `Inference Runtime cơ bản (CPU)` để ra sản phẩm test luồng data ngay. Chấp nhận nợ kỹ thuật (Technical Debt).
- **Đối với Cấp độ 2 & 3:** Refactor lại code, áp dụng Design Pattern cho luồng Cảnh báo. Cấu hình lại Model bằng `Hardware Acceleration (GPU/NPU)` để bứt tốc FPS.
- **Đối với Cấp độ 4 & 5:** Đóng gói toàn bộ hệ thống bằng **Công cụ Containerization** để đảm bảo máy nào mang ra test cũng chạy được y hệt nhau.

---

### 📋 Checklist Thực thi Cấp độ 1 (Nhận thức cơ bản)
- [ ] Khởi tạo thư mục `edge_agent`.
- [ ] Viết script xử lý ảnh để đọc luồng video từ webcam hoặc file `.mp4`.
- [ ] Tích hợp mô hình AI đã chọn vào hệ thống để chạy phân tích.
- [ ] Vẽ các ô vuông (Bounding Box) bao quanh các xe và người nhận diện được trên mỗi khung hình.
- [ ] (Tùy chọn) Truyền khung hình đã vẽ lên giao diện Web Dashboard bằng WebSockets để demo.

