# 🗺️ Kế Hoạch Thực Hiện (Product Roadmap)

Lộ trình phát triển dự án được tổ chức theo các Trụ cột Tính năng (Feature Pillars), trong đó thể hiện rõ sự tiến hóa từ các tính năng cơ bản (Cấp độ 1, 2) lên các tính năng suy luận nâng cao (Cấp độ 3, 4, 5).

```mermaid
mindmap
  root((RoadWatch<br/>Tiến hóa))
    Thị giác và Chuyển động
      Cấp 1: Nhận diện vật thể 2D *ưu tiên 5*
        Cấp 2: Ước lượng chiều sâu *ưu tiên 4*
        Cấp 3: Theo dõi đa mục tiêu ByteTrack *ưu tiên 4*
          Cấp 3: Nhận diện hành vi tạt đầu *ưu tiên 3*
    Đánh giá Rủi ro
      Cấp 2: Cảnh báo va chạm FCW tĩnh *ưu tiên 4*
        Cấp 3: Tính toán Thời gian TTC *ưu tiên 4*
    Nhận thức Hạ tầng
      Cấp 1: Nhận diện vạch kẻ đường *ưu tiên 5*
      Cấp 1: Nhận diện vùng an toàn *ưu tiên 5*
      Cấp 2: Đọc biển báo giao thông TSR *ưu tiên 3*
    Quyết định và Trải nghiệm
      Cấp 4: Câu cảnh báo Tiếng Việt động *ưu tiên 5*
      Cấp 4: Ma trận ưu tiên và Lọc nhiễu *ưu tiên 5*
        Cấp 5: Tích hợp SLM Zero-shot *ưu tiên 1*
    Thích ứng Môi trường
      Ngưỡng tĩnh mặc định
        Cấp 5: Thích ứng môi trường động *ưu tiên 2*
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

