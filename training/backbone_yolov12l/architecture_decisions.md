# Phân tích Quyết định Kiến trúc: 1-Stage (HydraNet) vs 2-Stage (Crop & ANN)

Tài liệu này ghi lại các suy luận và lý do thiết kế vì sao dự án **RoadWatch Hydranet** lựa chọn kiến trúc **1-Stage End-to-End Decoupled Head** thay vì kiến trúc **2-Stage (Cắt ảnh & Phân loại bằng mạng tuyến tính)** đối với bài toán nhận diện đèn tín hiệu giao thông (Head 2).

---

## 1. Tổng quan hai phương pháp

### Phương pháp A: 2-Stage Cascade (YOLO BBox + Crop + Mạng ANN)
- **Cơ chế:** Dùng mô hình YOLO gốc tìm vị trí (Bounding Box) của đèn tín hiệu. CPU nhảy vào cắt (Crop) các vùng ảnh đó (ví dụ 32x32 pixel). Đẩy các vùng ảnh đã cắt qua một mạng ANN/Linear siêu nhỏ để phân loại màu (Đỏ, Vàng, Xanh, Tắt).
- **Ưu điểm:** Cực kỳ dễ code (15-30 dòng). Hàm loss siêu đơn giản (CrossEntropyLoss). Train siêu tốc (vài phút).

### Phương pháp B: 1-Stage End-to-End (HydraNet Decoupled Head)
- **Cơ chế:** Từ tầng đặc trưng $C_3$ của Backbone YOLOv12-L, dữ liệu đi thẳng vào một Decoupled Head (chứa 2 nhánh song song: dự đoán BBox bằng thuật toán DFL và dự đoán Màu sắc bằng Class Logits) ngay trên cùng một Computation Graph.
- **Ưu điểm:** Tốc độ suy luận (Inference) chớp nhoáng (Real-time). Tối ưu hóa triển khai bằng TensorRT cực kỳ dễ dàng.

---

## 2. Các "Tử huyệt" khiến phương pháp 2-Stage (Crop & ANN) không được sử dụng trong hệ thống ADAS

Mặc dù phương pháp Crop & ANN rất tuyệt vời cho các đồ án nghiên cứu hoặc hệ thống Offline, nó hoàn toàn thất bại khi áp dụng vào một hệ thống xe tự lái/cảnh báo va chạm chạy theo thời gian thực (Real-time) trên phần cứng nhúng (Edge Device như Jetson Orin NX) vì 4 lý do chí mạng sau:

### 2.1. Cổ chai Hiệu suất (Latency Bottleneck) và Phá vỡ tính Song song
- **Bài toán luân chuyển Memory:** Ảnh từ GPU $\rightarrow$ Tọa độ BBox $\rightarrow$ Chuyển về CPU để Crop $\rightarrow$ Bơm lại lên GPU để chạy mạng ANN. Việc dữ liệu chạy qua lại giữa RAM hệ thống và VRAM sẽ gây ra "nút thắt cổ chai" băng thông, tạo ra độ trễ cực lớn.
- **Tụt FPS bất quy tắc:** Nếu trên khung hình không có đèn nào, thời gian xử lý là $15ms$. Nhưng nếu tới một ngã tư phức tạp có $10$ cái đèn, vòng lặp CPU phải cắt 10 ảnh, đẩy qua ANN 10 lần tuần tự. FPS sẽ trồi sụt thê thảm (có thể rớt từ 60 FPS xuống 15 FPS). Một hệ thống phanh khẩn cấp ADAS không chấp nhận độ trễ dao động (Jitter) như vậy.
- **Khắc phục bởi HydraNet:** 1-Stage Head xử lý 10 cái đèn hay 100 cái đèn thì thời gian tính toán của GPU vẫn gần như không đổi (Parallel Compute).

### 2.2. Sự "Ngây ngô" của mạng Linear và Bỏ phí Đặc trưng Ngữ cảnh
- Dùng `nn.Flatten()` để ép bẹp ảnh 32x32 thành vector 1D vô tình phá hủy hoàn toàn cấu trúc hình học của vật thể.
- Mạng ANN nhỏ bé chỉ nhìn thấy "các chấm màu" mà không có **Ngữ cảnh không gian (Global Context)**. Nó sẽ dễ dàng nhận nhầm một biển quảng cáo Neon neon màu đỏ, hoặc đèn hậu ô tô thành đèn giao thông.
- **Khắc phục bởi HydraNet:** Tầng $C_3$ (384 channels) chứa đựng góc nhìn toàn cục (Global Context). Mô hình hiểu rõ vị trí tương quan: "Vật thể sáng màu đỏ này đang nằm ở ngã tư, treo trên cột điện $\rightarrow$ Khả năng cao là đèn tín hiệu".

### 2.3. Lỗi tích lũy (Cascading Error)
- Mô hình YOLO gốc (Train trên COCO) chỉ giỏi tìm "những vật thể giống đèn". Nếu nó tìm thấy một chiếc đèn, nhưng BBox dự đoán bị lệch lạc (chỉ bao trọn một nửa đèn, phần còn lại là bầu trời) $\rightarrow$ Mạng ANN đằng sau sẽ nhận vào một chiếc ảnh rác và phân loại sai màu.
- Việc train lớp ANN tách biệt không thể sinh ra Gradient lan truyền ngược để ép mạng YOLO cắt BBox chuẩn lại.
- **Khắc phục bởi HydraNet:** Phương pháp Train End-to-End cho phép hàm Loss Phân loại (Classification Loss) và hàm Loss Hộp (DFL + CIoU) giao tiếp với nhau, ép mô hình phải nắn chỉnh BBox khớp khít nhất với đối tượng tỏa sáng để đạt độ chính xác phân loại cao.

### 2.4. Ác mộng Triển khai Phần cứng (Hardware Deployment Nightmare)
- Nếu dùng phương pháp Crop, khi triển khai sản phẩm lên xe (dùng C++ / TensorRT / DeepStream), kỹ sư phần mềm phải code tay vòng lặp nạp dữ liệu, đồng bộ hóa Memory, quản lý Thread cực kỳ khổ sở.
- **Khắc phục bởi HydraNet:** Tất cả mọi thứ (từ tìm vị trí đến ra màu sắc) được "đóng gói" thành 1 khối lượng toán học duy nhất. Xuất ra ĐÚNG MỘT file `.engine` duy nhất, bỏ vào DeepStream và mô hình chạy với tốc độ tối đa (65+ FPS).

## 3. Kết luận
Để chế tạo một sản phẩm thương mại ADAS chạy ở tốc độ 80km/h trên cao tốc, chúng ta bắt buộc phải đánh đổi sự "dễ dãi" lúc viết code để lấy hiệu suất cực hạn lúc vận hành. Đó là lý do kiến trúc **Decoupled Head 1-Stage (HydraNet)** ra đời.
