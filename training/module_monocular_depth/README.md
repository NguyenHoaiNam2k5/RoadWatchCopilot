# Monocular depth inference bằng Docker

Module chạy Depth Anything V2 cho một ảnh hoặc một thư mục ảnh. Mặc định container
dùng checkpoint local được mount từ `edge_agent/models/v2`, không cần tải model từ
Internet. Mỗi ảnh tạo ra:

- `*_depth.png`: ảnh `uint16`, giá trị pixel bằng độ sâu theo mét nhân `256`.
- `*_preview.png`: ảnh màu để xem nhanh (vật gần có màu ấm).
- `inference.json`: latency, metrics từng ảnh và metrics tổng hợp của cả dataset.

## Cấu trúc dữ liệu

Ảnh RGB và ground truth nằm trong hai folder riêng:

```text
module_monocular_depth/
├── image/
│   └── frame_001.jpg
└── groundtruth/
    └── frame_001.png
```

Hai folder có thể chứa các thư mục con, nhưng cấu trúc tương đối phải giống nhau.
Module hỗ trợ tên giống nhau (không bắt buộc cùng extension) và các quy ước sau:

```text
# KITTI
image/
2011_09_26_drive_0002_sync_image_0000000005_image_02.png
groundtruth/
2011_09_26_drive_0002_sync_groundtruth_depth_0000000005_image_02.png

# Các tên ground truth khác được hỗ trợ
frame_001_groundtruth_depth.png
frame_001_groundtruth.png
frame_001_gt.png
```

Ground truth phải là PNG một kênh dạng số nguyên, dùng chuẩn KITTI:
`depth_m = pixel / 256`; pixel `0` là không hợp lệ và không tham gia metrics.
Mặc định mọi ảnh RGB đều bắt buộc có ground truth tương ứng.

Metrics gồm MAE, RMSE, AbsRel, AbsRel theo các khoảng 0–20/30/50 m, SqRel,
RMSE(log), SILog, Log10, delta1/2/3, iMAE và iRMSE. Metrics tổng hợp được tính
theo toàn bộ pixel hợp lệ, không lấy trung bình đơn giản giữa các ảnh.

## Chạy bằng CPU

Từ thư mục này, tạo hai folder, copy dữ liệu vào rồi chạy:

```powershell
docker compose build
docker compose run --rm inference /image --ground-truth /groundtruth --output /outputs
```

Kết quả nằm trong `training/module_monocular_depth/outputs/`. Có thể chạy một ảnh:

```powershell
docker compose run --rm inference /image/example.jpg --ground-truth /groundtruth --output /outputs
```

## Chạy bằng NVIDIA GPU

Máy host cần NVIDIA driver và NVIDIA Container Toolkit. Build wheel PyTorch CUDA,
sau đó cấp GPU cho container:

```powershell
$env:TORCH_INDEX_URL = "https://download.pytorch.org/whl/cu130"
docker compose -f docker-compose.yml -f docker-compose.gpu.yml build
docker compose -f docker-compose.yml -f docker-compose.gpu.yml run --rm inference /image --ground-truth /groundtruth --output /outputs --device cuda
```

Nếu driver chỉ hỗ trợ một CUDA wheel khác, đổi hậu tố index (ví dụ `cu128`) cho phù
hợp. Xóa biến `TORCH_INDEX_URL` trước lần build CPU tiếp theo.

## Tùy chọn thường dùng

```text
--model /models/v1       dùng checkpoint v1
--device auto            tự chọn CUDA nếu có, nếu không dùng CPU
--ground-truth PATH      folder ground truth riêng để tính metrics
--max-depth-m 80         giới hạn độ sâu tối đa
--skip-existing          bỏ qua ảnh đã có đủ hai output
--no-recursive           không duyệt thư mục con
--no-local-files-only    cho phép tải Hugging Face model ID
--no-evaluate            chạy inference mà không yêu cầu/tính ground truth metrics
```

Để dùng model khác, mount thư mục checkpoint có `config.json`,
`preprocessor_config.json` và weights vào `/models`, rồi truyền `--model`.
