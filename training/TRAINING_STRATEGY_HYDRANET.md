# 🧠 Chiến lược Huấn luyện Đa nhiệm HydraNet (Decoupled Heads Strategy)

Tài liệu này quy định chiến lược cốt lõi của team khi huấn luyện mô hình đa nhiệm (HydraNet) cho dự án RoadWatch Copilot. Vui lòng đọc kỹ trước khi bắt tay vào code các module Training mới.

## 1. Nguyên Tắc Cốt Lõi (Core Principles)

Để giải quyết bài toán đa nhiệm (Nhận diện vật thể, Làn đường, Đèn giao thông, v.v.), chúng ta **KHÔNG** sử dụng phương pháp Multi-task Learning truyền thống (tính tổng Multi-task Loss và thiết kế Dataloader đa nhãn phức tạp). 

Thay vào đó, chiến lược của chúng ta là **Decoupled Training (Huấn luyện phân tách)**:
1. **Luôn luôn ĐÓNG BĂNG (Freeze) phần Backbone:** Trọng số của mạng xương sống (YOLOv12) được giữ nguyên tuyệt đối xuyên suốt quá trình train các Head.
2. **Train RIÊNG LẺ từng Head:** Mỗi bài toán (Head) sẽ được code, config dataset và train hoàn toàn độc lập với nhau.

### Ưu điểm của chiến lược này:
- Tránh hiện tượng nhiễu loạn Loss (Loss Imbalance) khi các bài toán "tranh giành" cập nhật trọng số của Backbone.
- Tận dụng được Dataloader mặc định siêu tốc của Ultralytics mà không phải viết lại.
- Dễ dàng debug, quản lý và phân chia công việc cho từng thành viên (mỗi người làm 1 Head).

---

## 2. Quy Trình Huấn Luyện Thực Tế (Workflow)

Quá trình huấn luyện một mô hình HydraNet hoàn chỉnh sẽ đi qua 3 bước như sau:

### BƯỚC 1: Xây dựng Module & Train độc lập
- Mỗi Head (VD: Traffic Lights, Lane) phải được tạo một thư mục module riêng (ví dụ `training/backbone_yolov12s/`).
- Trong script code (ví dụ `hydranet.py`), bật cờ `freeze_backbone=True` và chỉ khởi tạo duy nhất kiến trúc của Head mục tiêu.
- Chạy huấn luyện (train.py). Ultralytics sẽ sinh ra file kết quả (ví dụ `best.pt`).
- **Lưu ý:** File `best.pt` này thực chất chứa trọng số của *Backbone (đã đóng băng)* + *Trọng số của duy nhất Head vừa train*.

### BƯỚC 2: Train các Head khác (Tương tự)
- Lặp lại Bước 1 cho các bài toán tiếp theo. 
- Kết quả thu được sẽ là một tập hợp các file weights rời rạc. 
  - Ví dụ: `best_detect.pt`, `best_traffic_light.pt`, `best_lane.pt`, ...

### BƯỚC 3: Gộp Trọng Số (Weight Merging)
Vì các file `.pt` ở Bước 2 rời rạc và không thể trực tiếp mang đi inference cho toàn hệ thống, bước cuối cùng là gộp chúng lại.
1. Tạo một file script `merge_weights.py`.
2. Khai báo kiến trúc **HydraNet Tổng** (được khởi tạo với đầy đủ tất cả các Heads).
3. Viết vòng lặp load lần lượt các file `best_xxx.pt`. Dùng hàm `state_dict()` để trích xuất trọng số của từng Head và gán (load) vào kiến trúc tổng ở trên.
4. Export ra một file duy nhất: `hydranet_final.pt`. Đây sẽ là file được mang đi Inference ở thiết bị biên (Edge Device).

---

## 3. Kiến Trúc Tham Khảo (HydraNet Architecture)

Khi code một Head mới, bạn đấu nối tín hiệu theo đúng đặc tuyến trích xuất của Backbone. Các đặc trưng (Feature Maps) được chia sẻ từ YOLOv12 bao gồm:
- **C3 (Layer 4):** Phù hợp cho các Head cần độ phân giải không gian cao (Biển báo, Đèn giao thông).
- **C4 (Layer 6):** Phù hợp cho ngữ cảnh trung bình (Làn đường, Phân vùng mặt đường).
- **C5 (Layer 8):** Phù hợp cho nhận diện tổng thể (Object Detection chung).

> 💡 **Khẩu quyết:** Backbone đứng yên, Head tự biến đổi. Chia để trị, Gộp để chạy!

---

## 4. Tối ưu Hoá Môi trường & Dữ liệu (Mới cập nhật)

Khi triển khai trên các hạ tầng Cloud thực tế (như AWS EC2) thay vì các nền tảng thử nghiệm (như Kaggle), chúng ta cần tuân thủ triệt để các tư duy tối ưu sau:

### 4.1. Hiểu đúng về Giới hạn Phần cứng (Hardware Utilization)
- **Kiểm chứng tài nguyên:** AWS EC2 `g4dn.2xlarge` chỉ cung cấp **1 GPU Tesla T4 (16GB)**.
- **Tối đa hóa VRAM:** Thay vì sợ tràn RAM, hãy liên tục tinh chỉnh `batch_size` (vd: `batch=16`) sao cho bộ nhớ GPU đạt ngưỡng **90-95%** (khoảng ~14.1GB/16GB). Ultralytics có cơ chế tự động hạ batch nếu chạm trần, vì vậy cứ ép GPU chạy cật lực nhất có thể để tối đa hoá tốc độ.

### 4.2. Chiến lược Data Pruning (Active Learning)
- **Không bao giờ Train "mù quáng" 100% Data gốc:** Với các tập dữ liệu trích xuất từ Video hành trình (như BDD100k), việc ném toàn bộ 70.000 ảnh vào train là lãng phí vô ích do sự trùng lặp (Redundancy) rất cao. Hơn nữa, hàng chục ngàn ảnh hoàn toàn trống (không có bounding box mục tiêu).
- **Trích xuất "Tinh hoa":**
  1. Dùng Script Python lọc bỏ 100% các file nhãn trống (Empty labels).
  2. Bốc ngẫu nhiên (Random Sampling) khoảng **10,000 - 15,000 ảnh** (tương đương 15-20% tập gốc) để làm tập Baseline. Mức này đủ để mô hình hội tụ cực nhanh (rút ngắn thời gian từ vài ngày xuống vài tiếng) mà mAP vẫn tiệm cận mức hoàn hảo (90-95%).
  3. Dùng cơ chế **Symlink (Ổ đĩa ảo)** để tạo cấu trúc thư mục Data mới thay vì copy file vật lý, giúp tiết kiệm triệt để không gian lưu trữ và chi phí I/O trên Cloud.
