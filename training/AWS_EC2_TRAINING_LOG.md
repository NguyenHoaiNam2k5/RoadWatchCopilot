# Nhật ký Triển khai Huấn luyện (AWS EC2) - HydraNet Head 2 (Đèn giao thông)

**Ngày triển khai:** 26/08/2026
**Mục tiêu:** Di chuyển tiến trình huấn luyện Head 2 (Traffic Lights) từ nền tảng Kaggle sang máy chủ chuyên dụng AWS EC2, giải quyết các rào cản phần cứng và tối ưu hóa dữ liệu bằng Data Pruning.

## 1. Môi trường & Phần cứng
- **Instance AWS:** `g4dn.2xlarge`
- **GPU:** 1x NVIDIA Tesla T4 (16GB VRAM) - *(Khác với Kaggle có 2 GPU)*
- **CPU & RAM:** 8 vCPUs, 32GB RAM
- **Hệ điều hành:** Ubuntu
- **Vấn đề đã giải quyết:** Lỗi tương thích CUDA `Invalid handle. Cannot load symbol cublasLtCreate` do phiên bản PyTorch mặc định tự cập nhật lên nhân CUDA 13.0 không ổn định. Đã xử lý ngầm bằng cách gỡ bỏ và hạ cấp (downgrade) toàn bộ PyTorch về phiên bản **CUDA 12.4**.

## 2. Thiết lập Dữ liệu (Dataset)
- **Nguồn dữ liệu:** Tải toàn bộ dataset BDD100k (~6GB) trực tiếp từ AWS S3 bucket (`roadwatch-dataset-p162`) qua mạng nội bộ tốc độ cao.
- **Vấn đề gặp phải:** Nếu train mù quáng 100% dữ liệu gốc (70.000 ảnh Train), tiến trình sẽ mất rất nhiều ngày để hoàn thành. Hơn nữa, hơn 11.000 ảnh trong số đó hoàn toàn không chứa nhãn (Background images - rỗng).
- **Chiến lược Data Pruning (Active Learning Subset):**
  - Quét toàn bộ thư mục Labels.
  - Vứt bỏ ~31.000 ảnh (bao gồm ảnh rỗng và ảnh rác).
  - Tự động lấy mẫu ngẫu nhiên (Random Sampling) chính xác **15.000 ảnh tinh hoa (có nhãn)** để làm tập Train (Baseline/PoC).
  - Lấy mẫu **2.000 ảnh** cho tập Validation.
  - Sử dụng kỹ thuật **Symlink (Ổ đĩa ảo)** để tạo thư mục `bdd100k_subset` trỏ ngược về file gốc, giúp không tốn thêm byte dung lượng ổ cứng nào.

## 3. Tối ưu hóa Training Config (`train.py`)
- **Batch Size:** Set `batch=16`. Với 15.000 ảnh và kích thước `imgsz=1280`, GPU Tesla T4 (16GB) luôn chạy ở công suất cực đại (khoảng 14.1GB ~ 90-95% VRAM), tối đa hoá dòng chảy dữ liệu.
- **Workers:** Set `workers=8` để vắt kiệt luồng xử lý của 8 vCPUs.
- **Tiến trình ngầm:** Khởi chạy bằng `tmux` (`tmux new-session -d -s train ...`) giúp phiên huấn luyện liên tục an toàn 24/7 bất chấp trạng thái kết nối mạng của người dùng. 

## 4. Trạng thái hiện tại
Tiến trình Training 100 Epochs đang chạy ổn định. Quá trình quét cache cực nhanh, dự kiến thời gian hoàn thành một Epoch đã giảm đi gấp 5 lần so với ban đầu. 

**Lệnh theo dõi Live trên AWS:**
```bash
ssh -t -i "/run/media/t9/Data/in_in/key aws/RoadWatch-key-01.pem" -o StrictHostKeyChecking=no ubuntu@18.141.185.163 "tmux attach -t train"
```

---

# Nhật ký Chuẩn bị Huấn luyện - HydraNet Head 3 (Biển báo giao thông - Traffic Signs)

**Ngày cập nhật:** 27/08/2026
**Mục tiêu:** Xử lý bộ dữ liệu TT100K gốc, chuẩn hóa sang định dạng YOLOv12 và cấu hình pipeline để huấn luyện Head 3.

## 1. Xử lý Dữ liệu (Dataset Processor)
- **Nguồn dữ liệu:** Dataset `tt100k_2021` nguyên bản.
- **Chiến lược Gộp & Lọc Nhãn (Class Grouping & Filtering):**
  - Giữ lại 45 class thiết yếu trong file `giai_nghia.txt` và thêm 2 class xuất hiện nhiều trong dữ liệu (`i2r`, `i4l`).
  - Gộp tất cả các biển báo chỉ chứa con số (nhưng có hình dáng giống nhau) thành các class khái quát để AI dễ nhận diện form dáng, còn nội dung số sẽ dùng OCR sau này.
  - Các nhóm gộp: `speed_limit`, `min_speed_limit`, `weight_limit`, `height_limit`, `width_limit`, `axle_load_limit`.
- **Kết quả lọc:**
  - Đã xuất ra `8,959` ảnh (5,976 Train / 2,983 Val) và `23,219` bounding boxes.
  - Toàn bộ dữ liệu được copy độc lập (không chạm vào ảnh gốc) sang thư mục `data/RoadWatch_Dataset/traffic_signs_filtered` dưới định dạng YOLO.
  - Các script xử lý có thể tìm thấy tại thư mục `tools/dataset_processor/` (gồm `process_tt100k.py` và `visualize_dataset.py`).

## 2. Vấn đề Mất cân bằng Dữ liệu (Class Imbalance)
- Dataset có **38 classes** và bị mất cân bằng *rất nghiêm trọng*:
  - **Class ưu thế lớn:** `speed_limit` có tới **6,581** mẫu, `pn` có **2,963** mẫu.
  - **Class cực hiếm:** `width_limit` (35 mẫu) và `ps` (30 mẫu).
- **Lưu ý cho AI/User tiếp theo:** Cần cân nhắc áp dụng các biện pháp bù đắp imbalance như Focal Loss, Class Weights (tham số `cls_pw` trong YOLO), tự động Oversampling/Augmentation cho minority classes nếu thấy kết quả test bị lệch (bias) về các class lớn.

## 3. Thiết lập Training Config (`train.py`)
- **Môi trường cục bộ:** Việc khởi tạo model với ảnh quá lớn `imgsz=2048` trên máy có VRAM 12GB (RTX 3060) sẽ gây ra lỗi **CUDA Out Of Memory (OOM)** ngay cả khi batch size tự giảm xuống 1.
- **Giải pháp tạm thời:**
  - Code trong `training/head3_yolov12s/train.py` đã được chỉnh xuống `imgsz=1280` và `batch=4` để có thể chạy giả lập test pipeline trên máy tính cá nhân.
- **Next steps / Kế hoạch chạy thực tế:**
  - AI hoặc User tiếp theo cần đẩy (push) nguyên bộ dataset `traffic_signs_filtered` và thư mục `training/head3_yolov12s/` lên AWS EC2 (như đã làm với Head 2).
  - Khuyến nghị trả lại thông số `imgsz=2048` nếu phần cứng trên AWS (A10G 24GB VRAM) đủ khả năng gánh vác, để đảm bảo model nhận diện tốt các biển báo nhỏ ở xa.
