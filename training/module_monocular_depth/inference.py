"""Docker-friendly monocular metric-depth inference."""

from __future__ import annotations

import argparse
import json
import math
import os
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

SUPPORTED_EXTENSIONS = {".bmp", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}
DEPTH_PNG_SCALE = 256.0
ABS_REL_DEPTH_LIMITS_M = (20.0, 30.0, 50.0)


def is_ground_truth(path: Path) -> bool:
    stem = path.stem.lower()
    return "groundtruth_depth" in stem or stem.endswith(("_groundtruth", "_gt"))


def select_device(torch: Any, requested: str) -> str:
    if requested == "auto":
        return "cuda" if torch.cuda.is_available() else "cpu"
    if requested == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but is not available in the container")
    return requested


def discover_images(input_path: Path, recursive: bool) -> list[Path]:
    if input_path.is_file():
        if input_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise ValueError(f"unsupported image extension: {input_path.suffix}")
        if is_ground_truth(input_path):
            raise ValueError(f"input points to a ground-truth depth image: {input_path}")
        return [input_path]
    if not input_path.is_dir():
        raise FileNotFoundError(f"input does not exist: {input_path}")
    iterator = input_path.rglob("*") if recursive else input_path.glob("*")
    return sorted(
        path
        for path in iterator
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS and not is_ground_truth(path)
    )


def find_ground_truth(image_path: Path, image_root: Path, ground_truth_root: Path) -> Path | None:
    """Pair an RGB image with a label in a separate ground-truth tree."""

    relative = image_path.relative_to(image_root) if image_root.is_dir() else Path(image_path.name)
    label_dir = ground_truth_root / relative.parent
    candidates = [label_dir / relative.name, label_dir / f"{image_path.stem}.png"]
    if "_sync_image_" in image_path.stem:
        candidates.append(label_dir / (image_path.stem.replace("_sync_image_", "_sync_groundtruth_depth_", 1) + ".png"))
    candidates.extend(
        label_dir / (image_path.stem + suffix) for suffix in ("_groundtruth_depth.png", "_groundtruth.png", "_gt.png")
    )
    return next((path for path in dict.fromkeys(candidates) if path.is_file()), None)


def read_depth_png(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        encoded = np.asarray(image)
    if encoded.ndim != 2 or not np.issubdtype(encoded.dtype, np.integer):
        raise ValueError(f"ground-truth depth must be a single-channel integer PNG: {path}")
    if np.any(encoded < 0) or np.any(encoded > np.iinfo(np.uint16).max):
        raise ValueError(f"ground-truth values must fit uint16: {path}")
    depth_m = encoded.astype(np.float64) / DEPTH_PNG_SCALE
    depth_m[encoded == 0] = np.nan
    return depth_m


class DepthMetricAccumulator:
    """Pixel-weighted depth metrics over one or more images."""

    def __init__(self, max_depth_m: float) -> None:
        self.max_depth_m = max_depth_m
        self.images = 0
        self.pixels = 0
        self.abs_sum = self.square_sum = self.abs_rel_sum = 0.0
        self.sq_rel_sum = self.log_square_sum = self.log_sum = 0.0
        self.log10_sum = self.inverse_abs_sum = self.inverse_square_sum = 0.0
        self.range_sums = np.zeros(len(ABS_REL_DEPTH_LIMITS_M), dtype=np.float64)
        self.range_counts = np.zeros(len(ABS_REL_DEPTH_LIMITS_M), dtype=np.int64)
        self.delta_counts = np.zeros(3, dtype=np.int64)

    def update(self, prediction: np.ndarray, target: np.ndarray) -> None:
        if prediction.shape != target.shape:
            raise ValueError(f"prediction/ground-truth shape mismatch: {prediction.shape} != {target.shape}")
        valid = np.isfinite(target) & (target > 0) & (target <= self.max_depth_m)
        if not np.any(valid):
            raise ValueError("ground truth contains no valid pixels in the evaluation range")
        if np.any(valid & (~np.isfinite(prediction) | (prediction <= 0))):
            raise ValueError("prediction contains invalid values at valid ground-truth pixels")

        predicted = np.clip(prediction[valid].astype(np.float64), np.finfo(float).tiny, self.max_depth_m)
        expected = target[valid].astype(np.float64)
        difference = predicted - expected
        absolute = np.abs(difference)
        squared = difference**2
        relative = absolute / expected
        log_difference = np.log(predicted) - np.log(expected)
        inverse_difference = (1.0 / predicted) - (1.0 / expected)
        ratio = np.maximum(predicted / expected, expected / predicted)

        self.images += 1
        self.pixels += expected.size
        self.abs_sum += float(absolute.sum())
        self.square_sum += float(squared.sum())
        self.abs_rel_sum += float(relative.sum())
        self.sq_rel_sum += float((squared / expected).sum())
        self.log_square_sum += float((log_difference**2).sum())
        self.log_sum += float(log_difference.sum())
        self.log10_sum += float(np.abs(np.log10(predicted) - np.log10(expected)).sum())
        self.inverse_abs_sum += float(np.abs(inverse_difference).sum())
        self.inverse_square_sum += float((inverse_difference**2).sum())
        for index, limit in enumerate(ABS_REL_DEPTH_LIMITS_M):
            mask = expected <= limit
            self.range_sums[index] += float(relative[mask].sum())
            self.range_counts[index] += int(np.count_nonzero(mask))
        for index, threshold in enumerate((1.25, 1.25**2, 1.25**3)):
            self.delta_counts[index] += int(np.count_nonzero(ratio < threshold))

    def result(self) -> dict[str, int | float | None]:
        if self.pixels == 0:
            raise ValueError("cannot calculate metrics without valid ground-truth pixels")
        mean_log_square = self.log_square_sum / self.pixels
        mean_log = self.log_sum / self.pixels
        ranges = [
            float(total / count) if count else None
            for total, count in zip(self.range_sums, self.range_counts, strict=True)
        ]
        return {
            "images": self.images,
            "valid_pixels": self.pixels,
            "mae_m": self.abs_sum / self.pixels,
            "rmse_m": math.sqrt(self.square_sum / self.pixels),
            "abs_rel": self.abs_rel_sum / self.pixels,
            "abs_rel_0_20m": ranges[0],
            "abs_rel_0_30m": ranges[1],
            "abs_rel_0_50m": ranges[2],
            "sq_rel_m": self.sq_rel_sum / self.pixels,
            "rmse_log": math.sqrt(mean_log_square),
            "silog": 100.0 * math.sqrt(max(0.0, mean_log_square - mean_log**2)),
            "log10": self.log10_sum / self.pixels,
            "delta1": float(self.delta_counts[0] / self.pixels),
            "delta2": float(self.delta_counts[1] / self.pixels),
            "delta3": float(self.delta_counts[2] / self.pixels),
            "i_mae_1_per_km": 1000.0 * self.inverse_abs_sum / self.pixels,
            "i_rmse_1_per_km": 1000.0 * math.sqrt(self.inverse_square_sum / self.pixels),
        }


def sanitize_depth(depth: np.ndarray, shape: tuple[int, int], max_depth_m: float) -> np.ndarray:
    result = np.asarray(depth, dtype=np.float32).squeeze()
    if result.shape != shape:
        raise ValueError(f"model returned shape {result.shape}, expected {shape}")
    if not np.all(np.isfinite(result)):
        raise ValueError("model returned NaN or infinite depth values")
    return np.clip(result, np.finfo(np.float32).eps, max_depth_m)


def encode_depth_png(depth_m: np.ndarray) -> np.ndarray:
    """Encode metric depth using the KITTI convention: uint16 = metres * 256."""

    encoded = np.rint(depth_m * DEPTH_PNG_SCALE)
    return np.clip(encoded, 1, np.iinfo(np.uint16).max).astype(np.uint16)


def colorize_depth(depth_m: np.ndarray, max_depth_m: float) -> Image.Image:
    """Create an RGB preview without adding a matplotlib dependency."""

    normalized = np.clip(depth_m / max_depth_m, 0.0, 1.0)
    # A compact blue -> cyan -> yellow -> red gradient. Near pixels are warm.
    stops = np.array(
        [[68, 1, 84], [59, 82, 139], [33, 145, 140], [253, 231, 37]],
        dtype=np.float32,
    )
    position = (1.0 - normalized) * (len(stops) - 1)
    lower = np.floor(position).astype(np.intp)
    upper = np.minimum(lower + 1, len(stops) - 1)
    weight = (position - lower)[..., None]
    rgb = stops[lower] * (1.0 - weight) + stops[upper] * weight
    return Image.fromarray(np.rint(rgb).astype(np.uint8), mode="RGB")


class DepthEstimator:
    def __init__(self, model: str, device: str, local_files_only: bool, max_depth_m: float) -> None:
        try:
            import torch
            from transformers import AutoImageProcessor, AutoModelForDepthEstimation
        except ImportError as error:
            raise RuntimeError("install the packages in requirements.txt before inference") from error

        self._torch = torch
        self.device = select_device(torch, device)
        self.max_depth_m = max_depth_m
        self.processor = AutoImageProcessor.from_pretrained(
            model,
            local_files_only=local_files_only,
        )
        self.model = AutoModelForDepthEstimation.from_pretrained(
            model,
            local_files_only=local_files_only,
        ).to(self.device)
        self.model.eval()

    def predict(self, image: Image.Image) -> tuple[np.ndarray, float]:
        rgb = image.convert("RGB")
        height, width = rgb.height, rgb.width
        inputs = self.processor(images=rgb, return_tensors="pt")
        inputs = {name: tensor.to(self.device) for name, tensor in inputs.items()}
        if self.device == "cuda":
            self._torch.cuda.synchronize()
        started_at = time.perf_counter()
        with self._torch.inference_mode():
            outputs = self.model(**inputs)
        if self.device == "cuda":
            self._torch.cuda.synchronize()
        inference_ms = (time.perf_counter() - started_at) * 1000.0
        processed = self.processor.post_process_depth_estimation(
            outputs,
            target_sizes=[(height, width)],
        )
        raw_depth = processed[0]["predicted_depth"].detach().float().cpu().numpy()
        return sanitize_depth(raw_depth, (height, width), self.max_depth_m), inference_ms


def output_stem(image_path: Path, input_path: Path) -> Path:
    if input_path.is_file():
        return Path(image_path.stem)
    return image_path.relative_to(input_path).with_suffix("")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Depth Anything V2 metric-depth inference")
    parser.add_argument("input", type=Path, help="input image or directory")
    parser.add_argument(
        "--ground-truth",
        type=Path,
        help="separate directory containing uint16 ground-truth PNG files",
    )
    parser.add_argument("--output", type=Path, default=Path("/outputs"))
    parser.add_argument(
        "--model",
        default=os.getenv("MODEL_PATH", "/models/v2"),
        help="Hugging Face model ID or local model directory",
    )
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument("--max-depth-m", type=float, default=80.0)
    parser.add_argument("--local-files-only", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--recursive", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--skip-existing", action="store_true")
    parser.add_argument(
        "--evaluate",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="calculate metrics using --ground-truth (default: enabled)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not np.isfinite(args.max_depth_m) or not 0 < args.max_depth_m <= 255.0:
        raise ValueError("--max-depth-m must be in (0, 255] for uint16 PNG encoding")
    if args.evaluate:
        if args.ground_truth is None:
            raise ValueError("--ground-truth is required unless --no-evaluate is used")
        if not args.ground_truth.is_dir():
            raise NotADirectoryError(f"ground-truth directory not found: {args.ground_truth}")
    images = discover_images(args.input, args.recursive)
    if not images:
        raise ValueError(f"no supported images found in {args.input}")

    args.output.mkdir(parents=True, exist_ok=True)
    estimator = DepthEstimator(args.model, args.device, args.local_files_only, args.max_depth_m)
    records: list[dict[str, object]] = []
    dataset_metrics = DepthMetricAccumulator(args.max_depth_m) if args.evaluate else None
    processed = 0
    skipped = 0
    for index, image_path in enumerate(images, start=1):
        stem = output_stem(image_path, args.input)
        depth_path = args.output / stem.parent / f"{stem.name}_depth.png"
        preview_path = args.output / stem.parent / f"{stem.name}_preview.png"
        if args.skip_existing and depth_path.exists() and preview_path.exists():
            print(f"[{index}/{len(images)}] skip {image_path}", flush=True)
            depth_m = read_depth_png(depth_path)
            inference_ms = None
            skipped += 1
        else:
            depth_path.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(image_path) as image:
                depth_m, inference_ms = estimator.predict(image)
            encoded_depth = encode_depth_png(depth_m)
            Image.fromarray(encoded_depth, mode="I;16").save(depth_path)
            # Metrics use exactly the quantized values persisted to disk.
            depth_m = encoded_depth.astype(np.float64) / DEPTH_PNG_SCALE
            colorize_depth(depth_m, args.max_depth_m).save(preview_path)
            processed += 1
            print(
                f"[{index}/{len(images)}] {image_path} -> {depth_path} ({inference_ms:.1f} ms)",
                flush=True,
            )

        record: dict[str, object] = {
            "input": str(image_path),
            "depth": str(depth_path),
            "preview": str(preview_path),
            "width": int(depth_m.shape[1]),
            "height": int(depth_m.shape[0]),
            "inference_ms": inference_ms,
            "min_depth_m": float(np.nanmin(depth_m)),
            "max_depth_m": float(np.nanmax(depth_m)),
        }
        if dataset_metrics is not None:
            ground_truth_path = find_ground_truth(image_path, args.input, args.ground_truth)
            if ground_truth_path is None:
                raise FileNotFoundError(
                    f"ground truth for {image_path} not found under {args.ground_truth}; "
                    "expected the same relative filename, KITTI '_groundtruth_depth_', "
                    "or suffix '_groundtruth_depth', '_groundtruth', '_gt'"
                )
            target_depth_m = read_depth_png(ground_truth_path)
            image_metrics = DepthMetricAccumulator(args.max_depth_m)
            image_metrics.update(depth_m, target_depth_m)
            dataset_metrics.update(depth_m, target_depth_m)
            record["ground_truth"] = str(ground_truth_path)
            record["metrics"] = image_metrics.result()
        records.append(record)

    inference_times = [float(record["inference_ms"]) for record in records if record["inference_ms"] is not None]
    mean_ms = float(np.mean(inference_times)) if inference_times else None
    report = {
        "model": args.model,
        "device": estimator.device,
        "depth_png_scale": DEPTH_PNG_SCALE,
        "processed": processed,
        "skipped": skipped,
        "mean_inference_ms": mean_ms,
        "metrics": dataset_metrics.result() if dataset_metrics is not None else None,
        "images": records,
    }
    report_path = args.output / "inference.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if dataset_metrics is not None:
        metrics = dataset_metrics.result()
        print(
            "metrics: "
            f"MAE={metrics['mae_m']:.4f} m, RMSE={metrics['rmse_m']:.4f} m, "
            f"AbsRel={metrics['abs_rel']:.6f}, delta1={metrics['delta1']:.6f}"
        )
    print(f"completed: processed={processed}, skipped={skipped}, report={report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
