# 🧠 AI Training Pipeline

Thư mục này chứa toàn bộ quy trình xử lý dữ liệu và huấn luyện (training) các mô hình AI phục vụ dự án (YOLOv8-nano). 
**Lưu ý:** Thư mục này hoạt động hoàn toàn độc lập và tách biệt khỏi môi trường chạy thực tế (Inference) của Jetson Orin Nano.

## 🐳 Kiến trúc Docker cho Training (Modular Architecture)
Để đảm bảo tính linh hoạt, tránh xung đột thư viện (dependency conflicts) và tối ưu dung lượng khi dự án mở rộng, thư mục `training/` áp dụng quy tắc **mỗi module là một dự án Docker độc lập**.

**Quy tắc bắt buộc:**
- **KHÔNG** sử dụng chung một `Dockerfile` hay `requirements.txt` ở thư mục gốc `training/` cho tất cả các mô hình.
- Mỗi bài toán hoặc kiến trúc mô hình phải được đặt trong một thư mục con riêng biệt.
- **Mỗi thư mục con PHẢI CÓ `Dockerfile` và `requirements.txt` riêng**, chỉ chứa đúng những thư viện cần thiết cho môi trường đó.

Ngoại lệ cho artifact không dùng Python: `training/landing/` là frontend tĩnh
được đặt tại đây theo yêu cầu phân phối của dự án. Module này có `Dockerfile`
riêng và khóa dependency bằng `package-lock.json`; không tạo `requirements.txt`
rỗng vì không có Python runtime.

**Ví dụ cấu trúc chuẩn:**
```text
training/
├── module_yolov8_traffic/
│   ├── Dockerfile             <-- Dockerfile riêng cho YOLOv8
│   ├── requirements.txt       <-- (ultralytics, torch...)
│   └── train.py
├── module_face_recognition/
│   ├── Dockerfile             <-- Dockerfile riêng cho Face Recog
│   ├── requirements.txt       <-- (opencv, dlib...)
│   └── train.py
```

## 🌐 Landing độc lập

Landing RoadWatch có thể build và gửi riêng, không cần khởi động backend hay
các module training:

```bash
cd training/landing
docker compose up --build -d
```

Mở <http://localhost:8080>. Hướng dẫn đóng image thành file `.tar`, đổi port và
cấu hình URL dashboard nằm trong [`landing/README.md`](landing/README.md).

## 🗄️ Quản lý Dữ liệu (Dataset)
Vì dataset chứa hàng ngàn hình ảnh có dung lượng rất lớn, chúng ta **tuyệt đối không push** lên GitHub.
Toàn bộ tập dữ liệu (Images, Labels) được lưu trữ tại:
👉 **Google Drive Dự Án** (Xem link ở file README ngoài cùng).

Khi cần train, bạn tải file `.zip` từ Drive về thư mục `training/data/` và giải nén.

## 🚀 Hướng dẫn Huấn luyện

**Yêu cầu:** Môi trường cần có Card Đồ Họa rời (GPU NVIDIA, CUDA 11.x+) hoặc chạy trên Google Colab/Kaggle.

### 1. Cài đặt môi trường
```bash
python -m venv .venv
source .venv/bin/activate
pip install ultralytics torch torchvision
```

### 2. Chạy Script Training
Quá trình này sẽ sử dụng framework Ultralytics để fine-tune mô hình YOLOv8-nano trên tập dữ liệu giao thông Việt Nam.
```bash
python scripts/train.py --epochs 100 --batch 32
```
*Kết quả (Weights, Đồ thị Loss) sẽ được lưu trong thư mục `runs/detect/train/`.*

### 3. Export Model (Bắt buộc)
Mô hình mặc định sau khi train có định dạng PyTorch (`.pt`). Để chạy trên `edge_agent` với hiệu năng cao nhất (ONNX Runtime / TensorRT), ta cần export mô hình sang định dạng ONNX:

```bash
yolo export model=runs/detect/train/weights/best.pt format=onnx simplify=True
```
Sau đó, copy file `best.onnx` sang thư mục `edge_agent/models/` của dự án để test!
