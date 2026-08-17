#!/bin/bash
set -e

# =========================================================================
# KAGGLE ENTRY SCRIPT FOR YOLOPv2 (LAYER 1 OF ROADWATCH COPILOT)
# =========================================================================

# Tìm thư mục chứa script này để copy file không bị lỗi đường dẫn
SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

echo "1. Cloning CAIC-AD/YOLOPv2 (if not exists)..."
if [ ! -d "YOLOPv2" ]; then
    git clone https://github.com/CAIC-AD/YOLOPv2.git
fi
cd YOLOPv2

echo "2. Installing requirements (Kaggle compatible)..."
# Remove strict torch and numpy requirements so it uses Kaggle's pre-installed optimized versions
sed -i '/torch/d' requirements.txt
sed -i '/numpy/d' requirements.txt
pip install "numpy<2" pydantic -r requirements.txt

echo "3. Downloading pretrained weights..."
mkdir -p data/weights
if [ ! -f "data/weights/yolopv2.pt" ]; then
    wget -qO data/weights/yolopv2.pt https://github.com/CAIC-AD/YOLOPv2/releases/download/V0.0.1/yolopv2.pt
fi

echo "4. Downloading demo video..."
if [ ! -f "data/1.mp4" ]; then
    wget -qO data/1.mp4 "https://raw.githubusercontent.com/hustvl/YOLOP/main/inference/videos/1.mp4"
fi

echo "5. Copying our inference script into YOLOPv2 directory..."
cp "${SCRIPT_DIR}/kaggle_inference.py" .

echo "6. Running Layer 1 Inference and generating standard JSON lines output..."
# This script will read data/1.mp4 and output layer1_output.jsonl
python kaggle_inference.py --source data/1.mp4 --output-jsonl layer1_output.jsonl

echo "7. Copying the output back to root for easy download from Kaggle UI..."
cp layer1_output.jsonl ../layer1_output.jsonl

echo "========================================================================="
echo "Done! The output file layer1_output.jsonl has been generated."
echo "You can now download it from the Kaggle Output panel."
echo "========================================================================="
