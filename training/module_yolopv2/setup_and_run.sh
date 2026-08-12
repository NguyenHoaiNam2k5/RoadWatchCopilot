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

echo "5. Running inference demo on video..."
cp /workspace/demo_modified.py demo.py
# demo.py outputs to `runs/detect/exp`
# Không truyền --weights vào vì code của CAIC-AD bị lỗi xử lý list khi dùng cờ này (mặc định của nó đã tự lấy data/weights/yolopv2.pt rồi)
python demo.py --source /workspace/data/test/test_video_01_hd.mp4 --save-txt --save-conf


echo "6. Copying results to host mounted dir..."
OUTPUT_NAME="$(date +%Y%m%d_%H%M%S)"
mkdir -p /workspace/runs_output/$OUTPUT_NAME
cp -r runs/detect/exp/* /workspace/runs_output/$OUTPUT_NAME/

echo "Done!"
