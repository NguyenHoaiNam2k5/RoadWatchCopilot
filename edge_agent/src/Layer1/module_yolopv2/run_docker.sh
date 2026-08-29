#!/bin/bash
set -e

# Get absolute path of current directory
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

echo "Building Docker image yolopv2-test..."
docker build -t yolopv2-test "$DIR"

echo "Running Docker container with GPU access..."
# Create output directory
mkdir -p "$DIR/runs_output"

docker run --rm --gpus all \
    -v "$DIR/../../data:/workspace/data" \
    -v "$DIR/runs_output:/workspace/runs_output" \
    -v "$DIR/demo.py:/workspace/demo_modified.py" \
    -v "$DIR/kaggle_inference.py:/workspace/kaggle_inference_local.py" \
    yolopv2-test
