# 🗺️ Kế Hoạch Thực Hiện (Product Roadmap)

Lộ trình phát triển dự án được chia thành các cấp độ (Level) module rành mạch, đi từ cơ bản đến nâng cao.

### Cấp độ 1: Nhận thức cơ bản (Dễ - Xử lý từng khung hình độc lập)
Đây là các bài toán Computer Vision cơ bản, sử dụng các mô hình gọn nhẹ, không yêu cầu suy luận phức tạp.
- **Nhận diện chướng ngại vật 2D (Object Detection):** Đóng khung (Bounding Box) ô tô, xe máy, người đi bộ bằng YOLOv8-nano/YOLOv10-nano.
- **Nhận diện vạch kẻ đường cơ bản (Lane Detection):** Phát hiện vạch liền, vạch đứt thẳng phía trước đầu xe để làm cơ sở cho cảnh báo đè vạch.
- **Nhận diện vùng cấm/vùng an toàn (Drivable Area):** Phân vùng nhanh khu vực mặt đường xe có thể chạy được (không vướng lề đường, dải phân cách).

### Cấp độ 2: Đo lường & Trích xuất thông tin (Trung bình - Bắt đầu có Logic)
Cấp độ này yêu cầu kết hợp AI với các thuật toán hình học hoặc xử lý chuỗi (String) nhẹ.
- **Ước lượng chiều sâu qua hình ảnh 2D (Monocular Depth Estimation):** Vì không có LiDAR, hệ thống phải dùng logic hình học (Perspective/Pinhole) hoặc model AI nhẹ để ước lượng xe phía trước cách bao nhiêu mét.
- **Đọc biển báo giao thông (TSR - Traffic Sign Recognition):** Dùng YOLO để crop biển báo và chạy mô hình OCR siêu nhẹ để đọc các con số (giới hạn tốc độ) hoặc chữ (cấm vượt).
- **Cảnh báo va chạm phía trước (FCW) tĩnh:** Nếu phát hiện khoảng cách vật cản nhỏ hơn ngưỡng an toàn (ví dụ: < 5 mét), phát âm thanh bíp hoặc đọc cảnh báo.

### Cấp độ 3: Nhận thức theo thời gian & Động lượng (Khó - Xử lý chuỗi khung hình)
Ở mức này, AI không chỉ nhìn 1 ảnh mà phải ghi nhớ dữ liệu của các frame trước đó để dự đoán tương lai (Predictive).
- **Theo dõi đa mục tiêu thời gian thực (Multi-Object Tracking - ByteTrack):** Khắc phục lỗi AI "quên" vật thể khi bị che khuất tạm thời (Occlusion). Cấp ID riêng cho từng xe đang chạy trên đường.
- **Tính toán Thời gian va chạm (TTC - Time-To-Collision):** Thay vì chỉ đo khoảng cách tĩnh, tính toán vận tốc tương đối của xe phía trước. Dù xe cách 20m nhưng đang phanh gấp (vận tốc giảm đột ngột), hệ thống phải cảnh báo ngay lập tức.
- **Nhận diện hành vi "Tạt đầu" (Cut-in Detection):** (Đặc sản giao thông Việt Nam). Dự đoán quỹ đạo ngang của xe máy/ô tô khác xem họ có ý định lấn vào làn đường ngay trước mũi xe mình không, từ đó cảnh báo sớm trước 1-2 giây.

### Cấp độ 4: Hợp nhất ngữ cảnh & Lọc nhiễu UX (Rất Khó - Quyết định Sống còn của Sản phẩm)
Đây là ranh giới phân biệt một dự án sinh viên và một sản phẩm công nghiệp.
- **Đàn áp báo động giả (False Positive Suppression):** Thiết lập các Guardrails (bộ quy tắc an toàn) khắt khe. Nếu AI không chắc chắn >90%, thà không báo còn hơn báo sai gây ức chế cho tài xế.
- **Ma trận Ưu tiên Cảnh báo (Warning Arbitration):** Giải quyết tình huống nhiễu loạn. Ví dụ: Cùng lúc xe đè vạch (lỗi nhẹ), quá tốc độ (lỗi trung bình) và có người tạt đầu (lỗi mạng sống), hệ thống phải chặn 2 cảnh báo kia lại, chỉ phát loa to nhất cho tình huống tạt đầu để không làm tài xế hoảng loạn.
- **Tạo câu cảnh báo Tiếng Việt động (Dynamic TTS):** Thay vì các câu cứng nhắc, sinh ra các câu cảnh báo ghép theo ngữ cảnh thực tế (VD: "Chú ý xe máy tạt đầu bên phải", "Biển báo 60km/h phía trước").

### Cấp độ 5: Suy luận Ngữ cảnh Zero-shot (Giới hạn công nghệ Edge ADAS)
Đây là đỉnh cao công nghệ hiện tại cho các thiết bị Edge cấu hình giới hạn (như Jetson Orin Nano).
- **Tích hợp SLM (Small Language Model) cục bộ:** Đưa một mô hình ngôn ngữ siêu nhẹ (chỉ khoảng 0.5B - 1.5B tham số) chạy offline 100% trên chip. Thay vì viết code "If-Else" dài hàng ngàn dòng cho mọi tình huống, ta nạp các dữ liệu (Tốc độ xe, Khoảng cách vật, Loại biển báo) vào SLM ở dạng văn bản (Prompt). SLM sẽ tự suy luận logic của con người để quyết định có nên cảnh báo hay không.
- **Thích ứng Môi trường Động (Dynamic Domain Adaptation):** Hệ thống có khả năng tự nhận biết đang đi vào ban đêm, trời mưa to, hoặc sương mù chói sáng để tự động kích hoạt bộ trọng số (weights) hoặc thay đổi ngưỡng Confidence Threshold phù hợp, tối ưu độ chính xác mà không cần tài xế chỉnh tay.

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
- **Đối với các Module Cấp độ 1 & 2:** Châm ngôn là "Done is better than perfect". Chạy AI bằng `Inference Runtime cơ bản (CPU)` để ra sản phẩm test luồng data ngay. Chấp nhận nợ kỹ thuật (Technical Debt).
- **Đối với Cấp độ 3 & 4:** Refactor lại code, áp dụng Design Pattern cho luồng Cảnh báo. Cấu hình lại Model bằng `Hardware Acceleration (GPU/NPU)` để bứt tốc FPS.
- **Giai đoạn Hoàn thiện:** Đóng gói toàn bộ hệ thống bằng **Công cụ Containerization** để đảm bảo máy nào mang ra test cũng chạy được y hệt nhau.

---

### 📋 Checklist Thực thi MVP 2 Ngày (Module 1 - Cốt lõi)
- [ ] Khởi tạo thư mục `edge_agent`.
- [ ] Viết script xử lý ảnh để đọc luồng video từ webcam hoặc file `.mp4`.
- [ ] Tích hợp mô hình AI đã chọn vào hệ thống để chạy phân tích.
- [ ] Vẽ các ô vuông (Bounding Box) bao quanh các xe và người nhận diện được trên mỗi khung hình.
- [ ] (Tùy chọn) Truyền khung hình đã vẽ lên giao diện Web Dashboard bằng WebSockets để demo.

