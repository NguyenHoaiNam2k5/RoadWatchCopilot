import json
import os
import platform
import statistics
import time

import torch
import torchvision
from torchvision.models import MobileNet_V2_Weights, mobilenet_v2


def synchronize(device: torch.device) -> None:
    """Đợi GPU xử lý xong trước khi đo thời gian."""
    if device.type == "cuda":
        torch.cuda.synchronize(device)


def read_cgroup_value(path: str) -> str:
    """Đọc thông tin giới hạn cgroup nếu file tồn tại."""
    try:
        with open(path, "r", encoding="utf-8") as file:
            return file.read().strip()
    except OSError:
        return "unavailable"


def main() -> None:
    print("=" * 70)
    print("EDGE AI DEMO - MOBILENETV2 INFERENCE")
    print("=" * 70)

    print("\n[1] THÔNG TIN MÔI TRƯỜNG")
    print(f"Platform            : {platform.platform()}")
    print(f"Python CPU count    : {os.cpu_count()}")
    print(f"PyTorch version     : {torch.__version__}")
    print(f"Torchvision version : {torchvision.__version__}")
    print(f"CUDA available      : {torch.cuda.is_available()}")
    print(f"CUDA version        : {torch.version.cuda}")

    device = torch.device(
        "cuda" if torch.cuda.is_available() else "cpu"
    )

    print(f"Selected device     : {device}")

    if device.type == "cuda":
        print(f"GPU name            : {torch.cuda.get_device_name(0)}")
        properties = torch.cuda.get_device_properties(0)
        print(
            "GPU memory          : "
            f"{properties.total_memory / 1024**3:.2f} GB"
        )

    print("\n[2] GIỚI HẠN CGROUP")
    print(
        "CPU quota           : "
        f"{read_cgroup_value('/sys/fs/cgroup/cpu.max')}"
    )
    print(
        "Memory limit bytes  : "
        f"{read_cgroup_value('/sys/fs/cgroup/memory.max')}"
    )

    print("\n[3] LOAD MOBILENETV2")
    weights = MobileNet_V2_Weights.DEFAULT

    # Lần chạy đầu tiên sẽ tải trọng số pretrained từ Internet.
    model = mobilenet_v2(weights=weights)
    model = model.to(device)
    model.eval()

    print("MobileNetV2 loaded successfully.")
    print(f"Number of parameters: {sum(p.numel() for p in model.parameters()):,}")

    # Tensor ảnh mô phỏng: batch=1, RGB, 224x224.
    input_tensor = torch.randn(
        1,
        3,
        224,
        224,
        device=device,
    )

    print(f"Input shape          : {tuple(input_tensor.shape)}")

    print("\n[4] WARM-UP")
    warmup_runs = 20

    with torch.inference_mode():
        for _ in range(warmup_runs):
            model(input_tensor)

    synchronize(device)
    print(f"Completed {warmup_runs} warm-up runs.")

    print("\n[5] INFERENCE BENCHMARK")
    measured_runs = 100
    latencies_ms: list[float] = []

    with torch.inference_mode():
        for _ in range(measured_runs):
            synchronize(device)
            start = time.perf_counter()

            output = model(input_tensor)

            synchronize(device)
            end = time.perf_counter()

            latencies_ms.append((end - start) * 1000)

    probabilities = torch.softmax(output[0], dim=0)
    top_probabilities, top_indices = torch.topk(probabilities, 5)

    categories = weights.meta["categories"]

    print("\nTop-5 output from synthetic input:")
    for rank, (probability, class_index) in enumerate(
        zip(top_probabilities, top_indices),
        start=1,
    ):
        index = int(class_index.item())
        print(
            f"{rank}. {categories[index]:25s} "
            f"probability={probability.item():.6f}"
        )

    average_latency = statistics.mean(latencies_ms)
    median_latency = statistics.median(latencies_ms)
    sorted_latencies = sorted(latencies_ms)
    p95_index = int(0.95 * len(sorted_latencies)) - 1
    p95_latency = sorted_latencies[p95_index]
    fps = 1000.0 / average_latency

    peak_gpu_memory_mb = 0.0
    if device.type == "cuda":
        peak_gpu_memory_mb = (
            torch.cuda.max_memory_allocated(device) / 1024**2
        )

    result = {
        "status": "SUCCESS",
        "model": "MobileNetV2",
        "weights": str(weights),
        "device": str(device),
        "gpu": (
            torch.cuda.get_device_name(0)
            if device.type == "cuda"
            else None
        ),
        "input_shape": list(input_tensor.shape),
        "warmup_runs": warmup_runs,
        "measured_runs": measured_runs,
        "average_latency_ms": round(average_latency, 4),
        "median_latency_ms": round(median_latency, 4),
        "p95_latency_ms": round(p95_latency, 4),
        "estimated_fps": round(fps, 2),
        "peak_pytorch_gpu_memory_mb": round(
            peak_gpu_memory_mb,
            2,
        ),
    }

    print("\n[6] KẾT QUẢ")
    print(json.dumps(result, indent=2, ensure_ascii=False))

    with open(
        "results/inference_result.txt",
        "w",
        encoding="utf-8",
    ) as file:
        file.write(json.dumps(result, indent=2, ensure_ascii=False))

    print("\nMobileNetV2 inference completed successfully.")
    print("Result saved to results/inference_result.txt")
    print("=" * 70)


if __name__ == "__main__":
    main()