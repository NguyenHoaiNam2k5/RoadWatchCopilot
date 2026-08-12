FROM python:3.11-slim

ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/cache/huggingface

WORKDIR /app

RUN apt-get update \
    && apt-get install --no-install-recommends -y libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY training/module_monocular_depth/requirements.txt ./requirements.txt
RUN python -m pip install --no-cache-dir torch torchvision --index-url "${TORCH_INDEX_URL}" \
    && python -m pip install --no-cache-dir -r requirements.txt

COPY training/module_monocular_depth/inference.py ./inference.py

RUN mkdir -p /models /image /groundtruth /outputs /cache/huggingface

ENTRYPOINT ["python", "/app/inference.py"]
CMD ["--help"]
