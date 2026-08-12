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
    yolopv2-test
