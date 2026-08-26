# 🏛️ TÀI LIỆU KIẾN TRÚC & GIẢI PHÁP HUẤN LUYỆN HYDRANET V1
**Dự án:** RoadWatch Copilot — ADAS Edge AI System  
**Phần cứng đích:** NVIDIA Jetson Orin NX (Ampere sm_87, 1024 CUDA Cores, 32 Tensor Cores)  
**Thời gian cập nhật:** Tháng 08/2026  

---

## 1. TỔNG QUAN HỆ THỐNG & ĐỊNH HƯỚNG CỐT LÕI

Mục tiêu của giai đoạn này là thay thế mô hình YOLOPv2 cũ bằng kiến trúc **Multi-Task HydraNet V1 (5 trong 1)** với các tiêu chí tối thượng:
1. **Tối đa hóa trường nhìn & độ chính xác:** Sử dụng **Backbone YOLOv12-L (Large)** với cơ chế **Area Attention ($A^2$)** và **R-ELAN**.
2. **Đơn giản hóa & Giảm độ trễ (Latency):** Loại bỏ tầng Neck (FPN/PANet) ở bản V1 — chuyển sang mô hình **Direct-to-Head** (Cắm trực tiếp từ Backbone vào 5 Task Heads).
3. **Huấn luyện Mô-đun hóa (Trunk Freeze & Decoupled Heads):** Khóa cứng $100\%$ tham số của Backbone (`requires_grad = False`), chỉ train từng Head riêng biệt (mỗi Head chỉ mất 3 - 20 phút).
4. **Giải pháp ANN Đèn Giao Thông (Linear Probing):** Tận dụng BBox có sẵn từ YOLO, gắn lớp ANN 2 tầng siêu nhẹ ở cuối để phân loại màu sắc bằng hàm `CrossEntropyLoss` cơ bản trong đúng 2 - 3 phút.

---

## 2. SƠ ĐỒ KIẾN TRÚC MÔ HÌNH V1 (DIRECT-TO-HEAD)

```mermaid
graph TD
    Input["📹 Camera Input Frame (640x640x3 RGB)"]

    subgraph BACKBONE ["1. BACKBONE ĐÓNG BĂNG: YOLOV12-L (LARGE - ~26.4M Params)"]
        BB["<b>Trích xuất Đặc trưng Đa Tỉ lệ (Area Attention + R-ELAN)</b><br>• C3: 80x80x384 (Độ nét cao, mép vạch làn & biển báo nhỏ)<br>• C4: 40x40x768 (Không gian đặc trưng xe cộ & mặt đường)<br>• C5: 20x20x1024 (Ngữ nghĩa toàn cảnh)"]
    end

    subgraph HEADS ["2. NĂM TASK HEADS ĐỘC LẬP (DIRECT-TO-HEAD)"]
        H1["<b>🚗 Head 1: Object Detection (Xe & Người)</b><br>• Nhận từ: C4 (40x40x768)<br>• 4 Classes: Vehicle, Person, Motor, Bike<br>• Output: BBox [x, y, w, h, conf, class]"]
        H2["<b>🚦 Head 2: Traffic Light ANN Classifier</b><br>• Nhận từ: BBox Crop của YOLO + C3<br>• 4 States: Đỏ 🔴, Vàng 🟡, Xanh 🟢, Tắt ⚪<br>• Output: [x, y, w, h, state] (Train qua CrossEntropy 3 phút)"]
        H3["<b>🛑 Head 3: Traffic Sign Detector (Biển Báo)</b><br>• Nhận từ: C3 (80x80x384)<br>• 45 Classes: TT100K Chuẩn Quốc tế (pl50, pne...)<br>• Output: BBox [x, y, w, h, conf, sign_id]"]
        H4["<b>🛣️ Head 4: Drivable Area Decoder (Mặt Đường)</b><br>• Nhận từ: C4 (40x40x768)<br>• 4x ConvTranspose Decoder (768 -> 256 -> 128 -> 64 -> 3)<br>• Output: 3-Class Mask (640x640)"]
        H5["<b>🛣️ Head 5: Lane Line Decoder (Vạch Làn)</b><br>• Nhận từ: C3 (80x80x384)<br>• 3x ConvTranspose Decoder (384 -> 128 -> 64 -> 2)<br>• Output: Binary Lane Mask (640x640)"]
    end

    subgraph ENGINE ["3. TẦNG THỰC THI PHẦN CỨNG (JETSON ORIN NX)"]
        TRT["⚡ <b>NVIDIA TensorRT 10.x (FP16 Engine)</b><br>• Độ trễ: <b>~14 - 17 ms</b><br>• Tốc độ khung hình: <b>~58 - 65 FPS</b>"]
    end

    Input --> BB
    BB -->|"Tầng C4 (768 ch)"| H1
    BB -->|"Tầng C3 (384 ch)"| H2
    BB -->|"Tầng C3 (384 ch)"| H3
    BB -->|"Tầng C4 (768 ch)"| H4
    BB -->|"Tầng C3 (384 ch)"| H5

    H1 & H2 & H3 & H4 & H5 --> TRT
```

---

## 3. CHI TIẾT 5 TASK HEADS & GIẢI PHÁP HUẤN LUYỆN

### 🚗 Head 1: Phát hiện Phương tiện & Người đi bộ
* **Đầu vào:** Tầng $C_4$ ($40 \times 40 \times 768$).
* **Gộp nhãn chuẩn mực (Coarse Labeling):**
  * `0: vehicle` (Gộp tất cả: Ô tô con, Xe tải, Xe buýt, Xe khách, Xe bán tải).
  * `1: pedestrian` (Người đi bộ).
  * `2: motorcycle` (Xe máy — đối tượng trọng yếu tại Việt Nam).
  * `3: bicycle` (Xe đạp).
* **Ưu điểm:** Loại bỏ $100\%$ nhầm lẫn giữa các dòng xe ô tô/xe tải, tăng mạnh số lượng mẫu và cải thiện mAP cho thuật toán cảnh báo va chạm (FCW).

---

### 🚦 Head 2: Nhận diện Đèn Giao Thông qua Lớp ANN (Linear Probing)
* **Vấn đề đã giải quyết:** Không cần viết lại hàm Loss phức tạp (TaskAlignedAssigner / DFL) cho Bounding Box.
* **Giải pháp:**
  1. Sử dụng khả năng phát hiện BBox đèn giao thông có sẵn của YOLO.
  2. Cắt vùng ảnh cây đèn (Crop $32 \times 32$).
  3. Đưa qua lớp **ANN 2 tầng (`Linear(3*32*32, 128) -> ReLU -> Linear(128, 4)`)**.
* **4 Trạng thái phân loại:** `0: Đỏ 🔴`, `1: Vàng 🟡`, `2: Xanh 🟢`, `3: Tắt ⚪`.
* **Hàm Loss & Thời gian train:** `nn.CrossEntropyLoss()` cơ bản — **Hoàn thành sau 2 - 3 phút trên GPU!**

---

### 🛑 Head 3: Nhận diện Biển Báo Quốc Tế (TT100K Canonical)
* **Đầu vào:** Tầng $C_3$ ($80 \times 80 \times 384$) — giữ độ phân giải cao để đọc biển từ xa.
* **Tập nhãn Quốc tế Chuẩn (TT100K-45):**
  * Tốc độ: `pl20, pl30, pl40, pl50, pl60, pl70, pl80, pl100, pl120`.
  * Cấm: `pne` (Cấm vào), `pnl` (Cấm rẽ trái), `pnr` (Cấm rẽ phải), `pnu` (Cấm quay đầu), `pn` (Cấm đỗ)...
  * Cảnh báo: `w55` (Người đi bộ), `w57` (Trẻ em), `w32` (Gờ giảm tốc), `w13` (Cua trái)...
  * Hiệu lệnh: `m1` (Đi thẳng), `m2` (Rẽ phải), `m3` (Rẽ trái), `mr` (Vòng xuyến)...
* **Tầng Bản địa hóa Ứng dụng (i18n Mapping):**
  Mô hình AI dự đoán mã quốc tế (`pl50`), phần mềm ứng dụng tự động dịch sang mã hiệu **QCVN 41:2019** (`Biển P-127 Tối đa 50 km/h`) và phát âm thanh cảnh báo Tiếng Việt.

---

### 🛣️ Head 4: Phân vùng Mặt Đường (Drivable Area)
* **Đầu vào:** Tầng $C_4$ ($40 \times 40 \times 768$).
* **Kiến trúc Decoder:** 4 lớp tích chập chuyển vị (ConvTranspose2d) phóng to 16 lần về kích thước $640 \times 640$.
* **3 Mức phân loại Pixel:**
  * `Pixel = 0`: Không thể lái (Vỉa hè, rào chắn, cây cối, nhà cửa).
  * `Pixel = 1`: **Direct Drivable** (Làn đường xe mình đang chạy).
  * `Pixel = 2`: **Alternative Drivable** (Làn đường bên cạnh có thể chuyển làn sang).
* **Hàm Loss:** `Focal Loss + CrossEntropy`.

---

### 🛣️ Head 5: Vạch Kẻ Làn Đường (Lane Line Decoder)
* **Đầu vào:** Tầng $C_3$ ($80 \times 80 \times 384$).
* **Kiến trúc Decoder:** 3 lớp ConvTranspose2d phóng to 8 lần về $640 \times 640$.
* **Đầu ra:** Ảnh mặt nạ nhị phân (Binary Mask) được vẽ từ dữ liệu vector `poly2d` trong file JSON của BDD100K.
  * `Pixel = 0`: Nền đường.
  * `Pixel = 255`: Vạch kẻ làn đường.
* **Hàm Loss:** `Focal Loss + Dice Loss` (chuyên trị tình trạng mất cân bằng điểm ảnh vạch kẻ đường).

---

## 4. QUY CHUẨN CẤU TRÚC THƯ MỤC DỮ LIỆU ĐÍCH (DATASET SCHEMA)

```text
RoadWatch_Dataset/
├── images/
│   ├── train/                 # 000001.jpg, 000002.jpg... (Dùng chung cho cả 5 Head)
│   └── val/                   # 100001.jpg...
│
├── labels_objects/            # Nhãn 4 Class: Vehicle, Person, Motor, Bike (Head 1)
│   ├── train/ (000001.txt...)
│   └── val/
│
├── labels_traffic_lights/     # Nhãn 4 Trạng thái Màu Đèn (Head 2)
│   ├── train/ (000001.txt...)
│   └── val/
│
├── labels_traffic_signs/      # Nhãn TT100K Chuẩn Quốc Tế 45 Classes (Head 3)
│   ├── train/ (000001.txt...)
│   └── val/
│
├── masks_drivable/            # Mặt nạ Mặt đường 3-class Grayscale PNG (Head 4)
│   ├── train/ (000001.png...)
│   └── val/
│
└── masks_lanes/               # Mặt nạ Vạch Làn đường Binary PNG (Head 5)
    ├── train/ (000001.png...)
    └── val/
```

---

## 5. DỰ TOÁN HIỆU NĂNG TRÊN NVIDIA JETSON ORIN NX

| Thành phần | Độ trễ (Latency FP16) | Tốc độ khung hình (FPS) | Mức tiêu thụ VRAM |
| :--- | :--- | :--- | :--- |
| **Backbone YOLOv12-L (Frozen)** | ~6.5 ms | ~150 FPS (Standalone) | ~1.2 GB |
| **Head 1 (Objects)** | ~2.0 ms | — | ~150 MB |
| **Head 2 (Đèn ANN)** | ~0.5 ms | — | ~30 MB |
| **Head 3 (Biển báo)** | ~2.0 ms | — | ~150 MB |
| **Head 4 (Mặt đường Decoder)** | ~2.5 ms | — | ~200 MB |
| **Head 5 (Vạch làn Decoder)** | ~2.0 ms | — | ~150 MB |
| **TỔNG HỆ THỐNG HYDRANET V1** | **~15.5 ms** | **~60 - 65 FPS** | **~1.9 GB** |

👉 **Kết luận:** Hệ thống chạy vượt chuẩn thời gian thực (30 FPS) gấp đôi, độ trễ cực thấp (15ms), sẵn sàng tích hợp thẳng vào bộ điều khiển ADAS và hiển thị HUD Web!
