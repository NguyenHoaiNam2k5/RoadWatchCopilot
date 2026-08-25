# Architecture Document

## System Overview

[Tóm tắt 2-3 câu về kiến trúc hệ thống]

> **Lưu ý triển khai:** Hệ thống RoadWatch Copilot hỗ trợ kiến trúc phân tán (Distributed) để tách biệt Edge Agent và Web Cloud Dashboard. Vui lòng xem [DEPLOYMENT.md](file:///home/t9/code/P-162/docs/DEPLOYMENT.md) để biết chi tiết cấu hình Docker Compose cho AWS và nền tảng NVIDIA Jetson Orin NX.

## Architecture Diagram

```mermaid
graph TD
    Input["Camera Input Stream\n(Luồng Dữ liệu Camera Đầu vào)"] --> L1_Node

    subgraph TANG1 ["TẦNG 1: Unified Perception Engine (Động cơ Nhận thức Hợp nhất)"]
        L1_Node["GPU / TensorRT FP16\nShared Backbone (Mạng xương sống dùng chung)\n+ 3 Heads (3 Nhánh đầu ra tối giản)"]
        L1_Out["1. Box 2D (Khung nhận diện) & TSR (Nhận diện Biển báo)\n2. Depth Z (Ước lượng Chiều sâu)\n3. Lane Line Geometry (Hình học Vạch kẻ đường)"]
        L1_Node --> L1_Out
    end

    %% ===== ĐẦU RA TẦNG 1 =====
    L1_Out -->|"ĐẦU RA TẦNG 1:\nMảng tọa độ (Arrays), Giá trị Z, Đường cong Lane"| L2_Node

    subgraph TANG2 ["TẦNG 2: Kinematics Engine (Động cơ Động học)"]
        L2_Node["CPU C++ : Toán học & Vật lý chuyển động\n- ByteTrack (Theo dõi quỹ đạo đa mục tiêu)\n- TTC (Tính thời gian va chạm)\n- Cut-in (Nhận diện hình học tạt đầu)"]
    end

    %% ===== ĐẦU RA TẦNG 2 =====
    L2_Node -->|"ĐẦU RA TẦNG 2:\nMa trận Vector (ID xe, Quỹ đạo 3D, TTC, Cờ Tạt đầu)"| L3_Matrix

    subgraph TANG3 ["TẦNG 3: Priority & Decision Matrix (Ma trận Ưu tiên & Quyết định)"]
        L3_Matrix{"Rule-based\n(Phản xạ cứng dựa trên quy tắc)"}
        
        L3_FastAlert["🔴 FCW - Cảnh báo Khẩn cấp (TTC < 1.0s)\nPhát tiếng BÍP tức thì (0ms)\nGửi cờ MUTE (Tắt tiếng) để chặn Tầng 4"]
        L3_Matrix -- "Báo động Đỏ" --> L3_FastAlert
    end

    %% ===== ĐẦU RA TẦNG 3 =====
    L3_Matrix -->|"ĐẦU RA TẦNG 3:\nGói JSON Ngữ cảnh (Thời tiết, Mật độ, TTC)"| L4_SLM

    subgraph TANG4 ["TẦNG 4: Asynchronous SLM (Mô hình Ngôn ngữ Nhỏ Bất đồng bộ)"]
        L4_SLM["Background Thread (Luồng chạy ngầm)\nModule Phân tích Ngữ cảnh Động"]
        
        L4_Update["Dynamic Thresholding\n(Tính toán & Cập nhật Ngưỡng TTC mới)"]
        L4_TTS["Phát Tiếng Việt Động\nqua TTS (Chuyển văn bản thành giọng nói)"]
        
        L4_SLM -- "Phản hồi Logic" --> L4_Update
        L4_SLM -- "🟡 Cảnh báo Vàng" --> L4_TTS
    end

    %% ===== ĐẦU RA TẦNG 4 VÀ HỆ THỐNG VẬT LÝ =====
    L4_Update -.->|"ĐẦU RA TẦNG 4 (Ngầm):\nTham số Ngưỡng TTC mới"| L3_Matrix
    
    L3_FastAlert -->|"Tín hiệu Xung (Beep)"| Speaker(("🔊 HỆ THỐNG LOA\n(Cảnh báo Vật lý)"))
    L4_TTS -->|"ĐẦU RA ÂM THANH:\nFile Audio Tiếng Việt"| Speaker

    %% Định dạng màu sắc cho từng tầng (Subgraphs)
    style TANG1 fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
    style TANG2 fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
    style TANG3 fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px,color:#000
    style TANG4 fill:#e1f5fe,stroke:#0288d1,stroke-width:2px,color:#000
    
    %% Định dạng màu sắc cho các node bên trong
    style Input fill:#f5f5f5,stroke:#9e9e9e,stroke-width:2px,color:#000
    style L1_Node fill:#c8e6c9,stroke:#2e7d32,color:#000
    style L1_Out fill:#c8e6c9,stroke:#2e7d32,color:#000
    style L2_Node fill:#ffe0b2,stroke:#ef6c00,color:#000
    style L3_Matrix fill:#e1bee7,stroke:#7b1fa2,color:#000
    style L3_FastAlert fill:#ffcdd2,stroke:#c62828,stroke-width:2px,color:#000
    style L4_SLM fill:#b3e5fc,stroke:#0288d1,color:#000
    style L4_Update fill:#b3e5fc,stroke:#0288d1,color:#000
    style L4_TTS fill:#fff9c4,stroke:#fbc02d,stroke-width:2px,color:#000
    style Speaker fill:#ffcc80,stroke:#e65100,stroke-width:3px,color:#000
```

## Chi tiết Kiến trúc Hệ thống (4 Tầng)

### 1. Nguồn cung cấp Dữ liệu Đầu vào (Data Ingestion Stream)

* **Camera Input Stream (Luồng thu nhận tín hiệu quang học):** Đóng vai trò là cảm biến ngoại vi đầu nguồn. Phân hệ này chịu trách nhiệm thu nhận tín hiệu hình ảnh thô (raw frames) và truyền tải vào pipeline xử lý với tần số quét tiêu chuẩn (hoạch định ở mức 30 FPS). Quá trình này duy trì một luồng dữ liệu thời gian thực (real-time data streaming) liên tục, không ngắt quãng.

### 2. TẦNG 1: Unified Perception Engine (Phân hệ Nhận thức Thị giác Đa nhiệm)

Tầng này vận hành như một module trích xuất đặc trưng không gian (Spatial Feature Extraction Module), chuyên biệt cho việc giải mã và phân tách thông tin hình ảnh thành dữ liệu có cấu trúc.

* **Gia tốc Phần cứng (Hardware Acceleration):** Toàn bộ pipeline suy luận được phân luồng trực tiếp xử lý trên GPU. Việc ứng dụng thư viện TensorRT với định dạng độ chính xác bán định (Half-precision floating-point - FP16) giúp tối ưu hóa băng thông bộ nhớ bộ đệm và triệt tiêu độ trễ suy luận (inference latency).
* **Kiến trúc Mạng Nền tảng Chia sẻ (Shared Backbone Architecture):** Tích hợp duy nhất một bộ mã hóa (Encoder) để trích xuất tập đặc trưng chung (feature maps), khắc phục triệt để điểm nghẽn cổ chai (bottleneck) về VRAM so với việc phân mảnh thành nhiều mô hình CNN đơn nhiệm.
* **Kiến trúc Ba Nhánh Phân tách (Tri-Head Architecture):** Từ tập đặc trưng nền tảng, kiến trúc phân nhánh thành 3 luồng giải mã (decoders) để thu xuất thông tin:
  1. *2D Object Detection & TSR:* Định vị tọa độ hộp giới hạn (Bounding Box) của các tác nhân giao thông và phân loại ngữ nghĩa biển báo (Traffic Sign Recognition).
  2. *Monocular Depth Estimation:* Khởi tạo bản đồ chiều sâu (Depth Map), ước tính tọa độ $Z$ (khoảng cách tương đối) của các Bounding Box.
  3. *Lane Line Segmentation:* Nội suy cấu trúc hình học của vạch kẻ đường, xuất ra phương trình đường cong mô tả ranh giới làn.
* **Payload Đầu ra (Data Output):** Dữ liệu được tuần tự hóa thành các định dạng mảng (Tensors/Arrays), bao gồm ma trận tọa độ, vector $Z$, và thông số hình học, để chuyển giao cho Tầng 2. Tầng này được thiết kế thuần túy tĩnh (static analysis), tuyệt đối không bao hàm các thuật toán nội suy chuyển động.

### 2.1. Đề xuất Kiến trúc Nâng cấp TẦNG 1 (Next-Gen Layer 1 Architecture)

Trong định hướng phát triển tiếp theo, Tầng 1 sẽ được tái cấu trúc sang mô hình **Multi-Task Decoupled Heads** nhằm tối đa hóa hiệu năng và độ chi tiết của dữ liệu đầu vào. Dưới đây là sơ đồ chi tiết luồng xử lý của bản nâng cấp này:

```mermaid
graph TD
    %% Định nghĩa các Style màu sắc
    classDef inputStyle fill:#1e293b,stroke:#3b82f6,stroke-width:2px,color:#ffffff;
    classDef backboneStyle fill:#0f172a,stroke:#8b5cf6,stroke-width:2px,color:#ffffff;
    classDef neckStyle fill:#0f172a,stroke:#06b6d4,stroke-width:2px,color:#ffffff;
    classDef headStyle fill:#1e1b4b,stroke:#ec4899,stroke-width:2px,color:#ffffff;
    classDef engineStyle fill:#022c22,stroke:#10b981,stroke-width:2px,color:#ffffff;
    classDef outputStyle fill:#14532d,stroke:#22c55e,stroke-width:2px,color:#ffffff;

    %% Luồng dữ liệu chính
    Input["📹 Camera Feed (640x640 / 1280x720)"]:::inputStyle

    subgraph TANG1 ["1. BACKBONE (Trích xuất Đặc trưng)"]
        BB["<b>YOLOv12 R-ELAN / EfficientViT</b><br><i>Cơ chế Area Attention (A²) & Multi-Scale Linear Attention</i>"]:::backboneStyle
    end

    subgraph TANG2 ["2. NECK (Trộn Đặc trưng Đa tầng)"]
        Neck["<b>RepBiFPN / PAFPN</b><br><i>Trộn 2 chiều (Top-down & Bottom-up) + Tái tham số hóa RepConv</i>"]:::neckStyle
    end

    subgraph TANG3 ["3. MULTI-TASK DECOUPLED HEADS"]
        H1["<b>Head 1: Object Detection</b><br>• Anchor-Free, NMS-Free<br>• Bounding Box, Class, Velocity"]:::headStyle
        H2["<b>Head 2: Lane Line Decoder</b><br>• High-Res Upsampling (P3+P2)<br>• Focal + Dice Loss (Vector Polyline)"]:::headStyle
        H3["<b>Head 3: Drivable Area Mask</b><br>• BiSeNet Bilateral Decoder<br>• Phân vùng mặt đường di chuyển"]:::headStyle
        H4["<b>Head 4: Traffic Signs & OCR</b><br>• Trích xuất trực tiếp từ P3<br>• 29 nhãn chuẩn QCVN 41:2019"]:::headStyle
        H5["<b>Head 5: Traffic Lights</b><br>• Nhận diện trạng thái đèn tín hiệu<br>• Đỏ, Xanh, Vàng"]:::headStyle
    end

    subgraph TANG4 ["4. HARDWARE ACCELERATION ENGINE"]
        Engine["<b>NVIDIA TensorRT 10.x (FP16 / INT8 Engine)</b><br><i>Tự động Layer Fusion + FlashAttention Kernel trên Jetson Orin NX</i>"]:::engineStyle
        Perf["⚡ <b>Hiệu năng thực tế: 60 - 80 FPS | Độ trễ: 12 - 15 ms</b>"]:::outputStyle
    end

    %% Các đường liên kết dữ liệu
    Input --> BB
    BB -->|"Đặc trưng đa tỉ lệ: C3, C4, C5"| Neck

    Neck -->|"Tầng P3, P4, P5"| H1
    Neck -->|"Tầng P3, P2 (Skip)"| H2
    Neck -->|"Tầng P4"| H3
    Neck -->|"Tầng P3 (High-Res)"| H4
    Neck -->|"Tầng P4/P3"| H5

    H1 --> Engine
    H2 --> Engine
    H3 --> Engine
    H4 --> Engine
    H5 --> Engine

    Engine --> Perf
```

**Những đột phá chính của kiến trúc V2:**
* **Phân tách 5 luồng xử lý độc lập (Decoupled Heads):** Việc bóc tách nhận diện vật thể (Object Detection), nhận diện biển báo (Traffic Signs) và đèn tín hiệu (Traffic Lights) ra thành các Head riêng giúp tinh chỉnh Loss Function dễ dàng và cải thiện độ nhạy. Bổ sung thêm Head thứ 3 (Drivable Area) cho phép xác định trực tiếp ranh giới mặt đường an toàn.
* **Tối ưu hóa Phân bổ Đặc trưng (Feature Routing):** Dữ liệu đặc trưng (Feature Maps) từ tầng Neck được điều phối chiến lược (Ví dụ: Biển báo lấy trực tiếp từ P3 có độ phân giải cao để đọc OCR rõ nét; Mặt đường phân vùng từ P4 tập trung vào ngữ nghĩa không gian).
* **Hiệu năng Cực hạn (Hardware-Software Co-design):** Engine TensorRT 10.x kết hợp FlashAttention đẩy giới hạn thiết bị Jetson Orin NX lên mức 60 - 80 FPS với độ trễ (latency) nội bộ tầng Perception chỉ còn vỏn vẹn **12 - 15 ms**.

### 3. TẦNG 2: Kinematics Engine (Phân hệ Tính toán Động học)

Đảm nhiệm vai trò phân tích chuỗi thời gian (Time-series analysis) và biến đổi không gian. Nhận dữ liệu không gian tĩnh từ Tầng 1 và thiết lập các hệ quy chiếu động học.

* **Xử lý Đa luồng trên CPU (CPU-based Parallel Processing):** Nhằm cô lập hoàn toàn tài nguyên tính toán với mạng Neural, phân hệ này được thực thi thuần túy bằng ngôn ngữ C++ và các thư viện tính toán ma trận (như OpenCV, Eigen), đảm bảo độ trễ ở mức vi giây (microsecond latency).
* **Các thuật toán cốt lõi:**
  * *Multi-Object Tracking (ByteTrack):* Thuật toán liên kết dữ liệu (Data Association), gán định danh duy nhất (ID) để nội suy và bám sát quỹ đạo di chuyển (Trajectory) của từng mục tiêu qua chuỗi khung hình liên tiếp.
  * *TTC Calculation (Định lượng Time-to-Collision):* Giải quyết phương trình động học vi phân $TTC = \frac{Z}{\Delta v_z}$ giữa khoảng cách tương đối ($Z$) và vận tốc tiếp cận ($\Delta v_z$) nhằm lượng hóa rủi ro va chạm trực diện.
  * *Cut-in Detection (Phân tích Lấn làn):* Tính toán giao cắt hình học giữa vector quỹ đạo phương tiện lân cận và hàm số biên của làn đường để kích hoạt cờ cảnh báo hành vi tạt đầu.
* **Payload Đầu ra (Data Output):** Kết xuất một Ma trận Trạng thái (State Matrix) toàn diện, chứa các định lượng rủi ro: ID thực thể, Quỹ đạo tọa độ 3D, Giá trị biến thiên TTC, và Cờ Boolean (Cut-in Flag).

### 4. TẦNG 3: Priority & Decision Matrix (Ma trận Quyết định & Định tuyến Ưu tiên)

Hoạt động như một bộ điều khiển logic khả trình cấp thấp (Low-level Logic Controller), đảm bảo hệ thống phản ứng với các tình huống sinh tồn trong thời gian thực.

* **Cơ chế Tiền định (Deterministic Rule-based Mechanism):** Vận hành nghiêm ngặt dựa trên các điều kiện biên (Boundary Conditions) và cây quyết định logic (Logic Trees) được thiết lập sẵn, không phụ thuộc vào suy luận AI để tránh độ trễ không xác định.
* **Chu trình Xử lý Khẩn cấp (FCW - Forward Collision Warning):** Khi chỉ số rủi ro vượt ngưỡng tới hạn (Ví dụ: $TTC < 1.0\text{s}$), Tầng 3 lập tức thực thi chuỗi ngắt (Interrupt Sequence):
  1. Khởi chạy tín hiệu âm thanh cảnh báo tần số cao (BEEP) với độ trễ tiệm cận 0ms.
  2. Kích hoạt cờ trạng thái **MUTE (Ngắt can thiệp)**, tạm đình chỉ quyền truy cập loa của Tầng 4 nhằm ngăn chặn hiện tượng chồng lấn âm thanh (Audio Overlap) gây nhiễu loạn nhận thức người lái.
* **Payload Đầu ra (Data Output):** Đối với các khung hình phi khẩn cấp, hệ thống đóng gói các tham số vi mô (TTC, biến thiên vận tốc) vào cấu trúc JSON và chuyển tiếp vào Hàng đợi Thông điệp (Message Queue) của Tầng 4.

### 5. TẦNG 4: Asynchronous SLM (Phân hệ Mô hình Ngôn ngữ Bất đồng bộ)

Đóng vai trò là Bộ não Suy luận Ngữ cảnh bậc cao (High-level Contextual Reasoning Engine), xử lý các bài toán thích ứng và ra quyết định phi tuyến tính.

* **Cơ chế Thực thi Bất đồng bộ (Asynchronous Execution):** SLM (Small Language Model) được khởi tạo trong một luồng công việc nền (Background Worker Thread). Quá trình nội suy ngôn ngữ tự nhiên tiêu thụ 1-2 giây nhưng được thiết kế độc lập (Non-blocking), bảo toàn hoàn toàn băng thông duy trì tốc độ khung hình 30 FPS của Tầng 1 và 2.
* **Module Phân tích Ngữ cảnh Động (Dynamic Contextual Profiling):** Phân tích và trích xuất ngữ nghĩa từ gói JSON do Tầng 3 cung cấp nhằm tái tạo bức tranh toàn cảnh (Ví dụ: Lưu lượng giao thông dày đặc, điều kiện thời tiết khắc nghiệt).
* **Chu trình Phản hồi Kép (Dual Feedback Loop):**
  1. *Tham số hóa Ngưỡng động (Dynamic Thresholding):* Tính toán và điều phối lại các siêu tham số (Hyperparameters) về lại Tầng 3 (Data Pipeline ẩn). Ví dụ: SLM chủ động tăng biên độ cảnh báo rủi ro TTC từ 1.0s lên 1.5s khi suy luận được hệ số ma sát đường bộ giảm do mưa.
  2. *Cảnh báo Ngữ nghĩa (Semantic Alerting):* Khi phát hiện rủi ro tiệm cận (Báo động Vàng), SLM sinh ra các chỉ thị bằng ngôn ngữ tự nhiên và chuyển giao qua module Text-to-Speech (TTS), tuy nhiên luôn vận hành dưới sự ủy quyền ưu tiên của cờ MUTE từ Tầng 3.

### 6. Giao diện Đầu ra Vật lý (Physical Output Interface / Actuator)

Hệ thống Loa (Speaker System) là thiết bị ngoại vi cuối cùng, đóng vai trò giao diện tương tác Người - Máy (Human-Machine Interface - HMI).

* **Quản lý Định tuyến Âm thanh (Audio Routing Management):** Bộ điều khiển xử lý 2 dải tín hiệu độc lập:
  * *Tín hiệu Xung (Impulse Signal):* Kích hoạt trực tiếp từ Tầng 3, đòi hỏi băng thông ưu tiên tuyệt đối, tốc độ phản hồi tính bằng mili-giây, mang tính chất cưỡng chế phản xạ.
  * *Tín hiệu Audio Phổ rộng:* Chuỗi âm thanh TTS định dạng ngôn ngữ từ Tầng 4, mang tính chất khuyến nghị và cảnh báo sớm. Giao thức điều khiển của Tầng 3 đảm bảo không bao giờ xảy ra xung đột cấp phát tài nguyên (Resource Collision) giữa hai dải tín hiệu này.

