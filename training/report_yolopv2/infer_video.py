"""Run the packaged YOLOPv2 multi-task model on a video.

The output video contains object boxes, a drivable-area overlay, and a lane-line
overlay. Per-frame structured results and a run summary are written alongside it.
"""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import torch

from utils.utils import (
    driving_area_mask,
    lane_line_mask,
    letterbox,
    non_max_suppression,
    scale_coords,
    show_seg_result,
    split_for_trace_model,
)


MODULE_DIR = Path(__file__).resolve().parent
REPO_ROOT = MODULE_DIR.parent.parent
DEFAULT_MODEL = MODULE_DIR / "model.pt"
DEFAULT_SOURCE = REPO_ROOT / "data/test/test_video_01_hd.mp4"
DEFAULT_OUTPUT = MODULE_DIR / "outputs/test_video_01_hd_detected_new.mp4"
MODEL_WIDTH = 1280
MODEL_HEIGHT = 720


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--summary", type=Path)
    parser.add_argument("--detections", type=Path)
    parser.add_argument("--img-size", type=int, default=640)
    parser.add_argument("--conf", type=float, default=0.30)
    parser.add_argument("--iou", type=float, default=0.45)
    parser.add_argument("--device", default="auto")
    parser.add_argument(
        "--half", action=argparse.BooleanOptionalAction, default=True
    )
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


def prepare_frame(frame: np.ndarray, img_size: int, device: torch.device, half: bool):
    display = cv2.resize(frame, (MODEL_WIDTH, MODEL_HEIGHT), interpolation=cv2.INTER_LINEAR)
    network_image = letterbox(display, img_size, stride=32)[0]
    tensor = network_image[:, :, ::-1].transpose(2, 0, 1).copy()
    tensor = torch.from_numpy(tensor).to(device)
    tensor = tensor.half() if half else tensor.float()
    return display, tensor.unsqueeze(0).div_(255.0)


def sample_lane_points(mask: np.ndarray, step: int = 20) -> dict[str, list[list[float]]]:
    height, width = mask.shape
    middle = width // 2
    lanes: dict[str, list[list[float]]] = {"left": [], "right": []}
    for y in range(0, height, step):
        left = np.flatnonzero(mask[y, :middle] > 0)
        right = np.flatnonzero(mask[y, middle:] > 0)
        if left.size:
            lanes["left"].append([round(float(left.mean()), 2), y])
        if right.size:
            lanes["right"].append([round(float(middle + right.mean()), 2), y])
    return lanes


def draw_box(frame: np.ndarray, record: dict) -> None:
    x1, y1, x2, y2 = (int(round(value)) for value in record["xyxy"])
    color = (0, 255, 255)
    thickness = max(2, round(min(frame.shape[:2]) / 300))
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, thickness, cv2.LINE_AA)
    label = f'{record["class_name"]} {record["confidence"]:.2f}'
    scale = max(0.5, min(frame.shape[:2]) / 1400)
    (text_width, text_height), baseline = cv2.getTextSize(
        label, cv2.FONT_HERSHEY_SIMPLEX, scale, 2
    )
    label_bottom = max(y1, text_height + baseline + 6)
    cv2.rectangle(
        frame,
        (x1, label_bottom - text_height - baseline - 8),
        (x1 + text_width + 8, label_bottom),
        color,
        -1,
    )
    cv2.putText(
        frame,
        label,
        (x1 + 4, label_bottom - baseline - 4),
        cv2.FONT_HERSHEY_SIMPLEX,
        scale,
        (0, 0, 0),
        2,
        cv2.LINE_AA,
    )


def main() -> None:
    args = parse_args()
    if args.img_size != 640:
        raise ValueError("This traced YOLOPv2 package requires --img-size 640")
    if args.max_frames < 0:
        raise ValueError("--max-frames must be zero or positive")

    model_path = args.model.resolve()
    source_path = args.source.resolve()
    output_path = args.output.resolve()
    summary_path = (args.summary or output_path.with_suffix(".json")).resolve()
    detections_path = (
        args.detections
        or output_path.with_name(f"{output_path.stem}_perception.jsonl")
    ).resolve()
    if not model_path.is_file():
        raise FileNotFoundError(model_path)
    if not source_path.is_file():
        raise FileNotFoundError(source_path)

    device = resolve_device(args.device)
    use_half = bool(args.half and device.type == "cuda")
    model = torch.jit.load(str(model_path), map_location=device).eval()
    model = model.half() if use_half else model.float()

    capture = cv2.VideoCapture(str(source_path))
    if not capture.isOpened():
        raise RuntimeError(f"Could not open video: {source_path}")
    fps = capture.get(cv2.CAP_PROP_FPS) or 30.0
    source_width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    source_height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    source_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    target_frames = min(source_frames, args.max_frames) if args.max_frames else source_frames

    output_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    detections_path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(
        str(output_path),
        cv2.VideoWriter_fourcc(*"mp4v"),
        fps,
        (MODEL_WIDTH, MODEL_HEIGHT),
    )
    if not writer.isOpened():
        capture.release()
        raise RuntimeError(f"Could not create output video: {output_path}")

    processed = 0
    frames_with_objects = 0
    frames_with_lane = 0
    class_counts: Counter[str] = Counter()
    inference_seconds = 0.0
    interrupted = False
    started = time.perf_counter()

    try:
        with detections_path.open("w", encoding="utf-8") as detection_file:
            while processed < target_frames:
                ok, source_frame = capture.read()
                if not ok:
                    break
                frame, tensor = prepare_frame(
                    source_frame, args.img_size, device, use_half
                )

                inference_started = time.perf_counter()
                with torch.no_grad():
                    detection_output, area_logits, lane_logits = model(tensor)
                    raw_prediction, anchor_grid = detection_output
                    prediction = split_for_trace_model(
                        list(raw_prediction), anchor_grid
                    )
                    detections = non_max_suppression(
                        prediction, args.conf, args.iou
                    )[0].clone()
                    area_mask = driving_area_mask(area_logits)
                    lane_mask = lane_line_mask(lane_logits)
                if device.type == "cuda":
                    torch.cuda.synchronize(device)
                inference_seconds += time.perf_counter() - inference_started

                if len(detections):
                    detections[:, :4] = scale_coords(
                        tensor.shape[2:], detections[:, :4], frame.shape
                    ).round()
                    frames_with_objects += 1

                show_seg_result(frame, (area_mask, lane_mask), is_demo=True)
                objects = []
                for x1, y1, x2, y2, confidence, class_value in detections.cpu().tolist():
                    class_id = int(class_value)
                    class_name = f"class_{class_id}"
                    record = {
                        "class_id": class_id,
                        "class_name": class_name,
                        "confidence": round(float(confidence), 6),
                        "xyxy": [
                            round(float(value), 2) for value in (x1, y1, x2, y2)
                        ],
                    }
                    objects.append(record)
                    class_counts[class_name] += 1
                    draw_box(frame, record)

                lanes = sample_lane_points(lane_mask)
                if lanes["left"] or lanes["right"]:
                    frames_with_lane += 1
                detection_file.write(
                    json.dumps(
                        {
                            "frame": processed,
                            "timestamp_seconds": round(processed / fps, 3),
                            "objects": objects,
                            "lanes": lanes,
                            "mask_pixels": {
                                "drivable": int(np.count_nonzero(area_mask)),
                                "lane": int(np.count_nonzero(lane_mask)),
                            },
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                writer.write(frame)
                processed += 1

                if args.progress_every > 0 and (
                    processed % args.progress_every == 0 or processed == target_frames
                ):
                    elapsed = time.perf_counter() - started
                    print(
                        f"frames={processed}/{target_frames} "
                        f"processing_fps={processed / elapsed:.2f} "
                        f"objects={sum(class_counts.values())}",
                        flush=True,
                    )
    except KeyboardInterrupt:
        interrupted = True
        print(f"Interrupted after {processed} frames; finalizing files...", flush=True)
    finally:
        capture.release()
        writer.release()

    elapsed = time.perf_counter() - started
    summary = {
        "model": str(model_path),
        "source": str(source_path),
        "output": str(output_path),
        "perception_jsonl": str(detections_path),
        "device": str(device),
        "half": use_half,
        "img_size": args.img_size,
        "confidence_threshold": args.conf,
        "iou_threshold": args.iou,
        "source_width": source_width,
        "source_height": source_height,
        "source_fps": fps,
        "source_frames": source_frames,
        "output_width": MODEL_WIDTH,
        "output_height": MODEL_HEIGHT,
        "processed_frames": processed,
        "completed": processed == target_frames,
        "interrupted": interrupted,
        "frames_with_objects": frames_with_objects,
        "frames_with_lane": frames_with_lane,
        "objects_by_class_id": dict(class_counts),
        "total_objects": sum(class_counts.values()),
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
