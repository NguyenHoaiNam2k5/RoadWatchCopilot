# 🚀 Hướng Dẫn Train Trên Kaggle (Dành riêng cho Head 2)

Thư mục `kaggle_head2` này đã được tinh chỉnh 100% để tương thích tuyệt đối với Kaggle Notebook.

## 1. Chuẩn bị
1. **Upload thư mục này lên Kaggle** (Dưới dạng một Dataset, ví dụ đặt tên là `code-head2`).
2. **Đảm bảo Dataset ảnh (BDD100k) đã có trên Kaggle** (theo đúng đường dẫn bạn cung cấp).
3. Trong giao diện Kaggle Notebook, nhấn **Add Input** và thêm cả 2 dataset (code và ảnh) vào.

## 2. Các bước chạy trên Kaggle Notebook
Tạo lần lượt các Code Cell sau và chạy:

**Cell 1: Copy code từ Input sang Working (Bắt buộc vì Kaggle Input là Read-only)**
```bash
!cp -r /kaggle/input/code-head2/* /kaggle/working/
```

**Cell 2: Cài đặt thư viện**
```bash
!pip install ultralytics
```

**Cell 3: Chạy Train**
```bash
!python /kaggle/working/train.py
```

## 3. Tại sao thư mục này tương thích 100% với Kaggle?
- **dataset.yaml:** Đã được sửa đường dẫn tuyệt đối trỏ thẳng vào bộ dataset BDD100k trên Kaggle của bạn (`/kaggle/input/...`).
- **train.py:** Đã được thiết lập:
  - `imgsz: 1280` và `batch: 8` để học được vật thể nhỏ mà không bị văng lỗi VRAM (OOM).
  - Tự động lấy file `dataset.yaml` cùng thư mục, không lo sai đường dẫn.
  - `project: /kaggle/working/runs` để xuất thẳng model (.pt) ra thư mục gốc, giúp bạn dễ dàng bấm nút Download về máy.
