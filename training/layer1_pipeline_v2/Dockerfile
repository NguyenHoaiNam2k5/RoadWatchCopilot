# Tầng 1 Perception — bản chạy độc lập, dựng video đã chú giải từ 1 video vào.
#
# Base là ảnh pytorch chính thức chứ không phải nvidia/cuda thuần: torch + CUDA
# + cuDNN đã khớp sẵn với nhau. Tự cài torch lên nvidia/cuda là chỗ hay hỏng
# nhất (dễ kéo nhầm bản CPU-only rồi mất GPU mà không báo lỗi).
#
# Bộ 2.6.0+cu124 / ultralytics 8.4.130 là bộ ĐÃ CHẠY ĐƯỢC trên EC2 T4 của dự án,
# không phải bộ mới nhất — chọn cái đã kiểm chứng.
FROM pytorch/pytorch:2.6.0-cuda12.4-cudnn9-runtime

# libGL + libglib: OpenCV cần, kể cả bản headless.
# ffmpeg: để đọc/ghi mp4.
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 libglib2.0-0 ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Mã nguồn trước, trọng số sau: sửa code thì Docker không phải nạp lại 297 MB.
COPY *.py ./
COPY weights/ ./weights/

# Ultralytics mặc định ghi vào $HOME; trong container $HOME có thể chỉ đọc.
ENV YOLO_CONFIG_DIR=/tmp/Ultralytics \
    MPLCONFIGDIR=/tmp/mpl \
    PYTHONUNBUFFERED=1

# Không dùng ENTRYPOINT dạng shell: giữ nguyên tham số người dùng truyền vào.
ENTRYPOINT ["python", "run_pipeline.py"]
CMD ["--help"]
