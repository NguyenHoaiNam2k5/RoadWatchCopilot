#!/bin/bash
set -e

echo "1. Cloning CAIC-AD/YOLOPv2..."
if [ ! -d "YOLOPv2" ]; then
    git clone https://github.com/CAIC-AD/YOLOPv2.git
fi
cd YOLOPv2

echo "2. Installing requirements..."
# Bỏ qua việc cài đặt lại torch/torchvision vì Base Image đã cài sẵn bản 2.0.1 tương thích
sed -i '/torch/d' requirements.txt
# Sửa lỗi phiên bản numpy 2.x không tương thích
sed -i '/numpy/d' requirements.txt
pip install "numpy<2" -r requirements.txt

echo "3. Downloading pretrained weights..."
mkdir -p data/weights
if [ ! -f "data/weights/yolopv2.pt" ]; then
    wget -qO data/weights/yolopv2.pt https://github.com/CAIC-AD/YOLOPv2/releases/download/V0.0.1/yolopv2.pt
fi

echo "4. Downloading official YOLOP demo video..."
if [ ! -f "data/1.mp4" ]; then
    wget -qO data/1.mp4 "https://raw.githubusercontent.com/hustvl/YOLOP/main/inference/videos/1.mp4"
fi

echo "5. Running Layer 1 Inference (Local JSONL output)..."
cp /workspace/kaggle_inference_local.py kaggle_inference.py
python kaggle_inference.py --source /workspace/data/test/test_video_01_hd.mp4 --output-jsonl /workspace/data/test_video_01_hd_l1_out.jsonl

echo "Done!"


echo "Done!"
