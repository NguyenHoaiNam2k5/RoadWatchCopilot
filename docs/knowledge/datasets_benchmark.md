# Danh sách Datasets & Benchmarks

1. **Nhận diện vật thể 2D (2D Object Detection)**
- COCO Val2017 (Tập Validation): Tiêu chuẩn vàng của thế giới. Tải cực dễ bằng 1 dòng lệnh qua torchvision.datasets hoặc Hugging Face. Dùng để đo chỉ số mAP50 và mAP50-95.
- BDD100K Object Detection (Tập Val): Bộ dữ liệu giao thông thực tế. Có sẵn dạng công khai trên Hugging Face (`datasets.load_dataset("bdd100k")`), chứa đầy đủ xe máy, ô tô, người đi bộ trong điều kiện đường phố.

2. **Ước lượng chiều sâu (Monocular Depth Estimation)**
- NYU Depth V2 (Subset): Bài test phổ biến nhất cho chiều sâu. Tải trực tiếp trong 1 giây từ Hugging Face Datasets. Dùng để đo độ sai lệch khoảng cách (Absolute Relative Error - Abs Rel).
- KITTI Depth Prediction (Tập công khai trên Kaggle): Bản đóng gói sẵn trên Kaggle (không cần vào trang chủ KITTI điền form). Dùng để test khả năng đo khoảng cách mét ($m$) từ 1 camera trước.

3. **Theo dõi đa mục tiêu ByteTrack (Multi-Object Tracking - MOT)**
- MOT17 (Validation Set): Đấu trường chuẩn mực cho ByteTrack. Tải file .zip trực tiếp từ trang motchallenge.net hoặc Kaggle mà không cần tạo tài khoản phức tạp. Đo chỉ số MOTA và IDF1.
- VisDrone-MOT: Bộ test theo dõi góc nhìn giao thông hỗn hợp (xe máy, người đi bộ). Tải mở hoàn toàn từ GitHub/Kaggle, cực kỳ phù hợp với kịch bản xe máy đan xen tại Việt Nam.

4. **Nhận diện hành vi tạt đầu (Cut-in Behavior Detection)**
- Dashcam Accident Dataset (DAD): Tập video camera hành trình ghi lại các tình huống nguy cơ cao (tạt đầu, phanh gấp). Tải công khai từ GitHub gengshan-y/DAD.
- Honda Research Institute Driving Dataset (HDD - Cut-in Subset): Tập dữ liệu nhãn hành vi lái xe mở hoàn toàn trên Kaggle, chuyên dùng để test thuật toán phát hiện xe cắt ngang đầu xe.

5. **Cảnh báo va chạm FCW tĩnh (Static Forward Collision Warning)**
- Euro NCAP AEB/FCW Synthetic Test Suite: Bộ kịch bản khoảng cách tĩnh (10m, 5m, 3m) được đóng gói thành các đoạn script Python mở trên GitHub. Chạy thử nghiệm offline trong 5 phút.
- NHTSA Pre-Crash Scenario Suite (CARLA Town01 Mock): Kịch bản đo khoảng cách an toàn tĩnh dựng sẵn trên simulator CARLA, tải code test miễn phí từ GitHub.

6. **Tính toán Thời gian TTC (Time-to-Collision)**
- KITTI Raw Video Sequences (Seq 0005 & 0009): Chuỗi khung hình liên tục kèm Ground Truth tốc độ và khoảng cách. Tải trực tiếp file video ngắn từ Kaggle/Hugging Face để test công thức tính $TTC = \frac{Distance}{Relative Speed}$.
- CARLA Collision Evaluator Script: Bộ script Python công khai trên GitHub dùng để tự động tính độ chính xác của cảnh báo TTC dựa trên file Log video.

7. **Nhận diện vạch kẻ đường (Lane Detection)**
- TuSimple Lane Detection Benchmark: Bài test dễ làm nhất thế giới cho vạch kẻ đường. Tải file .json và ảnh mở 100% trên GitHub TuSimple/tusimple-benchmark.
- CULane (Subset trên Kaggle): Bộ test vạch kẻ đường trong điều kiện thực tế (chói sáng, bóng râm). Đã được cộng đồng đưa lên Kaggle tải bằng 1 click.

8. **Nhận diện vùng an toàn (Drivable Area / Free Space)**
- BDD100K Drivable Area Subset: Phân vùng khu vực xe có thể di chuyển. Tải bản gán nhãn sẵn trực tiếp qua thư viện datasets của Hugging Face.
- KITTI Road Dataset: Tải file .zip phân vùng mặt đường trực tiếp từ trang chủ KITTI (phân mục Road) không cần đăng nhập.

9. **Đọc biển báo giao thông TSR (Traffic Sign Recognition)**
- GTSRB (German Traffic Sign Recognition Benchmark): Bộ test biển báo phổ biến nhất. Tải tự động bằng 1 dòng code Python: `torchvision.datasets.GTSRB()`.
- LISA Traffic Sign Dataset: Bộ dữ liệu biển báo giao thông quay bằng camera hành trình, tải mở 100% trên Kaggle.

10. **Câu cảnh báo Tiếng Việt động (Dynamic Vietnamese Voice Warning)**
- VIVOS Dataset: Bộ dữ liệu âm thanh tiếng Việt mở do AILab phát hành. Tải miễn phí 100% để test độ tự nhiên và thời gian trễ (latency) khi phát âm thanh TTS.
- PhoTTS (Piper-Vietnamese Quality Suite): Tập test chất lượng giọng đọc Tiếng Việt cho các mô hình TTS mỏng nhẹ, tải trực tiếp từ Hugging Face.

11. **Ma trận ưu tiên và Lọc nhiễu (Priority Matrix & Noise Filtering)**
- CARLA ADAS Warning Rules Testbed: Bộ test case dạng code Python (Unit tests) giả lập 20 tình huống cảnh báo chồng lấp (vừa đè vạch vừa có xe tạt đầu) để chấm điểm ma trận quyết định.
- NuScenes Risk Alert Matrix (JSON Testbed): Tập dữ liệu kịch bản rủi ro trích xuất dạng file .json mở trên GitHub, giúp chạy test độ chính xác của thuật toán lọc nhiễu không cần GPU.

12. **Tích hợp SLM Zero-shot (Traffic VLM / SLM Reasoning)**
- DriveLM (OpenDriveLab / Wayve): Bộ câu hỏi - đáp (VQA) về lý giải tình huống giao thông dành riêng cho các mô hình ngôn ngữ nhỏ/thị giác. Tải file câu hỏi dạng JSON công khai trên Hugging Face.
- DRAMA (Driving Risk Assessment and Action Dataset): Tập dữ liệu đánh giá lý do gây nguy hiểm và hành động xử lý, tải mở từ GitHub.

13. **Thích ứng môi trường động (Dynamic Environment Adaptation)**
- BDD100K Night & Rainy Split: Lọc dữ liệu ban đêm và trời mưa từ BDD100K bằng các tag nhãn có sẵn trên Hugging Face để test mô hình khi điều kiện ánh sáng kém.
- ACDC (Adverse Conditions Dataset with Cityscapes): Bộ benchmark chuyên test AI trong 4 điều kiện thời tiết khắc nghiệt (Mưa, Sương mù, Tuyết, Ban đêm). Tải mở trên Hugging Face/Kaggle.
