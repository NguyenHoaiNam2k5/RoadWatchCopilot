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
