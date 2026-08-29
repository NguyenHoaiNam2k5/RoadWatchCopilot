FROM pytorch/pytorch:2.0.1-cuda11.7-cudnn8-runtime

# Install system dependencies for OpenCV and downloading
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y \
    git \
    wget \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

# Copy requirements
COPY requirements.txt /workspace/
RUN pip install -r requirements.txt && pip install pydantic

# Copy run script
COPY setup_and_run.sh /workspace/
RUN chmod +x setup_and_run.sh

CMD ["./setup_and_run.sh"]
