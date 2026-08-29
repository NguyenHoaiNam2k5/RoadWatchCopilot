"""Run a pickled HydraNet checkpoint on video and draw every detection.

The checkpoint defines the class names; this avoids assigning Head 3 traffic-
sign labels to a checkpoint that was accidentally trained as Head 2.
"""

from __future__ import annotations

import argparse
import colorsys
import json
import sys
import time
from collections import Counter
from pathlib import Path

import cv2
import torch
from ultralytics.data.augment import LetterBox
from ultralytics.utils.nms import non_max_suppression
from ultralytics.utils.ops import scale_boxes


MODULE_DIR = Path(__file__).resolve().parent
DEFAULT_MODEL = MODULE_DIR / "runs/hydranet_yolov12s-7/weights/best.pt"
DEFAULT_SOURCE = MODULE_DIR.parents[1] / "data/test/test_video3.mp4"
DEFAULT_OUTPUT = MODULE_DIR / "test_video3_hydranet_yolov12s-7_best.mp4"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--summary", type=Path)
    parser.add_argument("--detections", type=Path)
    parser.add_argument("--imgsz", type=int, default=1280)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--iou", type=float, default=0.45)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--half", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--max-frames", type=int, default=0)
    parser.add_argument("--progress-every", type=int, default=300)
    return parser.parse_args()


def resolve_device(requested: str) -> torch.device:
    if requested == "auto":
        requested = "cuda:0" if torch.cuda.is_available() else "cpu"
    device = torch.device(requested)
    if device.type == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but is not available")
    return device


def normalize_names(names, class_count: int) -> dict[int, str]:
    if isinstance(names, list):
        result = {index: str(name) for index, name in enumerate(names)}
    elif isinstance(names, dict):
        result = {int(index): str(name) for index, name in names.items()}
    else:
        result = {}
    return {index: result.get(index, f"class_{index}") for index in range(class_count)}


def load_model(path: Path, device: torch.device, use_half: bool):
    # The trusted local checkpoint contains ``hydranet.HydraNet`` rather than
    # only a state_dict. Make that training module importable before unpickling.
    sys.path.insert(0, str(MODULE_DIR))
    checkpoint = torch.load(path, map_location="cpu", weights_only=False)
    model = checkpoint.get("ema") or checkpoint.get("model")
    if model is None:
        raise ValueError(f"Checkpoint has neither 'ema' nor 'model': {path}")
    # Legacy HydraNet forward loops over all stored backbone/neck layers even
    # though its Detect head consumes only C3 (layer 4). Truncation is exactly
    # equivalent numerically and avoids computing unused C4/C5 features.
    backbone = getattr(model, "backbone", None)
    if backbone is not None and len(backbone) > 5:
        model.backbone = torch.nn.ModuleList(list(backbone[:5]))
    model = model.float().to(device).eval()
    half = bool(use_half and device.type == "cuda")
    if half:
        model.half()
    class_count = int(getattr(getattr(model, "head2", None), "nc", getattr(model, "nc", 0)))
    if class_count < 1:
        raise ValueError("Could not determine checkpoint class count")
    names = normalize_names(getattr(model, "names", None), class_count)
    return model, names, half, checkpoint.get("train_args", {})


def class_color(class_id: int, name: str) -> tuple[int, int, int]:
    fixed = {
        "red": (0, 0, 255),
        "yellow": (0, 220, 255),
        "green": (0, 210, 0),
        "none": (210, 210, 210),
    }
    if name.lower() in fixed:
        return fixed[name.lower()]
    red, green, blue = colorsys.hsv_to_rgb((class_id * 0.61803398875) % 1.0, 0.8, 1.0)
    return int(blue * 255), int(green * 255), int(red * 255)


def preprocess(frame, imgsz: int, device: torch.device, half: bool) -> torch.Tensor:
    resized = LetterBox(new_shape=(imgsz, imgsz), auto=False, stride=32)(image=frame)
    tensor = torch.from_numpy(resized[:, :, ::-1].copy()).permute(2, 0, 1)
    dtype = torch.float16 if half else torch.float32
    return tensor.to(device=device, dtype=dtype).div_(255.0)


def draw_detections(
    frame,
    detections: torch.Tensor,
    names: dict[int, str],
) -> tuple[Counter[str], list[dict]]:
    counts: Counter[str] = Counter()
    records: list[dict] = []
    line_width = max(3, round(min(frame.shape[:2]) / 300))
    font_scale = max(0.55, min(frame.shape[:2]) / 1500)
    for x1, y1, x2, y2, confidence, class_id_value in detections.cpu().tolist():
        class_id = int(class_id_value)
        name = names.get(class_id, f"class_{class_id}")
        color = class_color(class_id, name)
        counts[name] += 1
        p1, p2 = (round(x1), round(y1)), (round(x2), round(y2))
        cv2.rectangle(frame, p1, p2, color, line_width, cv2.LINE_AA)
        label = f"{name} {confidence:.2f}"
        (text_width, text_height), baseline = cv2.getTextSize(
            label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 2
        )
        label_bottom = max(p1[1], text_height + baseline + 6)
        cv2.rectangle(
            frame,
            (p1[0], label_bottom - text_height - baseline - 8),
            (p1[0] + text_width + 8, label_bottom),
            color,
            -1,
        )
        cv2.putText(
            frame,
            label,
            (p1[0] + 4, label_bottom - baseline - 4),
            cv2.FONT_HERSHEY_SIMPLEX,
            font_scale,
            (0, 0, 0),
            2,
            cv2.LINE_AA,
        )
        records.append(
            {
                "class_id": class_id,
                "class_name": name,
                "confidence": round(float(confidence), 6),
                "xyxy": [round(float(value), 2) for value in (x1, y1, x2, y2)],
            }
        )
    return counts, records


def main() -> None:
    args = parse_args()
    model_path, source_path = args.model.resolve(), args.source.resolve()
    output_path = args.output.resolve()
    summary_path = (args.summary or output_path.with_suffix(".json")).resolve()
    detections_path = (
        args.detections or output_path.with_name(f"{output_path.stem}_detections.jsonl")
    ).resolve()
    if not model_path.is_file():
        raise FileNotFoundError(model_path)
    if not source_path.is_file():
        raise FileNotFoundError(source_path)
    if args.batch < 1:
        raise ValueError("--batch must be positive")

    device = resolve_device(args.device)
    if device.type == "cuda":
        torch.backends.cudnn.benchmark = True
    model, names, half, train_args = load_model(model_path, device, args.half)
    print(f"checkpoint classes ({len(names)}): {names}", flush=True)
    if "head3_yolov12s/runs" in model_path.as_posix() and len(names) != 38:
        print(
            "WARNING: this checkpoint is not the expected 38-class Head 3 model; "
            "labels are taken from checkpoint metadata.",
            flush=True,
        )

    capture = cv2.VideoCapture(str(source_path))
    if not capture.isOpened():
        raise RuntimeError(f"Could not open video: {source_path}")
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = capture.get(cv2.CAP_PROP_FPS) or 30.0
    source_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    target_frames = min(source_frames, args.max_frames) if args.max_frames else source_frames

    output_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    detections_path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(
        str(output_path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height)
    )
    if not writer.isOpened():
        capture.release()
        raise RuntimeError(f"Could not create output video: {output_path}")

    total_counts: Counter[str] = Counter()
    frames_with_detections = 0
    processed = 0
    inference_seconds = 0.0
    started = time.perf_counter()
    interrupted = False

    try:
        with detections_path.open("w", encoding="utf-8") as detection_file:
            while processed < target_frames:
                frames = []
                while len(frames) < args.batch and processed + len(frames) < target_frames:
                    ok, frame = capture.read()
                    if not ok:
                        break
                    frames.append(frame)
                if not frames:
                    break

                tensor = torch.stack(
                    [preprocess(frame, args.imgsz, device, half) for frame in frames]
                )
                inference_started = time.perf_counter()
                with torch.inference_mode():
                    raw = model(tensor)
                    prediction = raw[0] if isinstance(raw, tuple) else raw
                    batch_detections = non_max_suppression(
                        prediction,
                        conf_thres=args.conf,
                        iou_thres=args.iou,
                        nc=len(names),
                        max_det=300,
                    )
                if device.type == "cuda":
                    torch.cuda.synchronize(device)
                inference_seconds += time.perf_counter() - inference_started

                for frame, detections in zip(frames, batch_detections):
                    frame_index = processed
                    detections = detections.clone()
                    if len(detections):
                        detections[:, :4] = scale_boxes(
                            (args.imgsz, args.imgsz), detections[:, :4], frame.shape[:2]
                        ).round()
                        counts, records = draw_detections(frame, detections, names)
                        total_counts.update(counts)
                        frames_with_detections += 1
                    else:
                        records = []
                    detection_file.write(
                        json.dumps(
                            {
                                "frame": frame_index,
                                "timestamp_seconds": round(frame_index / fps, 3),
                                "detections": records,
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                    writer.write(frame)
                    processed += 1

                if args.progress_every > 0 and (
                    processed % args.progress_every < len(frames) or processed == target_frames
                ):
                    elapsed = time.perf_counter() - started
                    print(
                        f"frames={processed}/{target_frames} "
                        f"processing_fps={processed / elapsed:.2f} "
                        f"detections={sum(total_counts.values())}",
                        flush=True,
                    )
    except KeyboardInterrupt:
        interrupted = True
        print(f"Interrupted cleanly after {processed} frames; finalizing output...", flush=True)
    finally:
        capture.release()
        writer.release()

    elapsed = time.perf_counter() - started
    summary = {
        "model": str(model_path),
        "source": str(source_path),
        "output": str(output_path),
        "detections_jsonl": str(detections_path),
        "device": str(device),
        "half": half,
        "imgsz": args.imgsz,
        "batch": args.batch,
        "confidence_threshold": args.conf,
        "iou_threshold": args.iou,
        "checkpoint_classes": names,
        "checkpoint_training_data": train_args.get("data"),
        "source_width": width,
        "source_height": height,
        "source_fps": fps,
        "source_frames": source_frames,
        "processed_frames": processed,
        "completed": processed == target_frames,
        "interrupted": interrupted,
        "frames_with_detections": frames_with_detections,
        "detections_by_class": dict(total_counts),
        "total_detections": sum(total_counts.values()),
        "elapsed_seconds": round(elapsed, 3),
        "processing_fps": round(processed / elapsed, 3) if elapsed else 0.0,
        "mean_inference_ms_per_frame": (
            round(1000 * inference_seconds / processed, 3) if processed else 0.0
        ),
    }
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
