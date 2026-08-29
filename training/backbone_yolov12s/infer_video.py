"""Run the custom HydraNet traffic-light checkpoint on a video.

The AWS checkpoint stores a pickled ``hydranet.HydraNet`` instance, so it
cannot be passed directly to ``ultralytics.YOLO``.  This runner loads that
model, applies Ultralytics-compatible letterboxing and NMS, and writes an
annotated MP4.
"""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path

import cv2
import torch
from ultralytics.data.augment import LetterBox
from ultralytics.utils.nms import non_max_suppression
from ultralytics.utils.ops import scale_boxes


CLASS_NAMES = ("red", "yellow", "green", "none")
CLASS_COLORS = (
    (0, 0, 255),
    (0, 215, 255),
    (0, 200, 0),
    (200, 200, 200),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--summary", type=Path)
    parser.add_argument("--imgsz", type=int, default=1280)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--iou", type=float, default=0.45)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument("--max-frames", type=int, default=0)
    parser.add_argument("--progress-every", type=int, default=100)
    return parser.parse_args()


def resolve_device(requested: str) -> torch.device:
    if requested == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but is not available")
    if requested == "auto":
        requested = "cuda" if torch.cuda.is_available() else "cpu"
    return torch.device(requested)


def load_model(path: Path, device: torch.device) -> torch.nn.Module:
    # weights_only=False is required because this trusted local checkpoint
    # contains the custom HydraNet module, not only a state_dict.
    checkpoint = torch.load(path, map_location=device, weights_only=False)
    model = checkpoint.get("ema") or checkpoint.get("model")
    if model is None:
        raise ValueError(f"Checkpoint does not contain 'ema' or 'model': {path}")
    model = model.float().to(device).eval()
    return model


def preprocess(frame, imgsz: int, device: torch.device) -> torch.Tensor:
    resized = LetterBox(new_shape=(imgsz, imgsz), auto=False, stride=32)(image=frame)
    tensor = torch.from_numpy(resized[:, :, ::-1].copy()).permute(2, 0, 1)
    return tensor.unsqueeze(0).to(device=device, dtype=torch.float32).div_(255.0)


def draw_detections(frame, detections: torch.Tensor) -> Counter[str]:
    counts: Counter[str] = Counter()
    for x1, y1, x2, y2, confidence, class_id in detections.cpu().tolist():
        index = int(class_id)
        name = CLASS_NAMES[index] if 0 <= index < len(CLASS_NAMES) else f"class_{index}"
        color = CLASS_COLORS[index] if 0 <= index < len(CLASS_COLORS) else (255, 255, 255)
        counts[name] += 1
        p1, p2 = (int(x1), int(y1)), (int(x2), int(y2))
        cv2.rectangle(frame, p1, p2, color, 2, cv2.LINE_AA)
        label = f"{name} {confidence:.2f}"
        (text_width, text_height), baseline = cv2.getTextSize(
            label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1
        )
        label_y = max(p1[1], text_height + baseline + 2)
        cv2.rectangle(
            frame,
            (p1[0], label_y - text_height - baseline - 4),
            (p1[0] + text_width + 4, label_y),
            color,
            -1,
        )
        cv2.putText(
            frame,
            label,
            (p1[0] + 2, label_y - baseline - 2),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 0, 0),
            1,
            cv2.LINE_AA,
        )
    return counts


def main() -> None:
    args = parse_args()
    if not args.model.is_file():
        raise FileNotFoundError(args.model)
    if not args.source.is_file():
        raise FileNotFoundError(args.source)

    device = resolve_device(args.device)
    model = load_model(args.model, device)
    letterbox_shape = (args.imgsz, args.imgsz)

    capture = cv2.VideoCapture(str(args.source))
    if not capture.isOpened():
        raise RuntimeError(f"Could not open video: {args.source}")

    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = capture.get(cv2.CAP_PROP_FPS) or 30.0
    source_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    target_frames = min(source_frames, args.max_frames) if args.max_frames else source_frames

    args.output.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(
        str(args.output), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height)
    )
    if not writer.isOpened():
        capture.release()
        raise RuntimeError(f"Could not create output video: {args.output}")

    class_counts: Counter[str] = Counter()
    frames_with_detections = 0
    processed = 0
    inference_seconds = 0.0
    started = time.perf_counter()

    try:
        while processed < target_frames:
            ok, frame = capture.read()
            if not ok:
                break

            tensor = preprocess(frame, args.imgsz, device)
            inference_started = time.perf_counter()
            with torch.inference_mode():
                raw = model(tensor)
                prediction = raw[0] if isinstance(raw, tuple) else raw
                detections = non_max_suppression(
                    prediction,
                    conf_thres=args.conf,
                    iou_thres=args.iou,
                    nc=len(CLASS_NAMES),
                    max_det=300,
                )[0]
            # PyTorch 2.13 marks tensors created inside inference_mode as
            # immutable outside that context. Clone after leaving the block
            # before Ultralytics rescales boxes in place.
            detections = detections.clone()
            inference_seconds += time.perf_counter() - inference_started

            if len(detections):
                detections[:, :4] = scale_boxes(
                    letterbox_shape, detections[:, :4], frame.shape[:2]
                ).round()
                frames_with_detections += 1
                class_counts.update(draw_detections(frame, detections))

            processed += 1
            cv2.putText(
                frame,
                f"HydraNet Head 2 | frame {processed}/{target_frames}",
                (20, 38),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9,
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )
            writer.write(frame)

            if args.progress_every > 0 and processed % args.progress_every == 0:
                elapsed = time.perf_counter() - started
                print(
                    f"frames={processed}/{target_frames} "
                    f"processing_fps={processed / elapsed:.2f} "
                    f"detections={sum(class_counts.values())}",
                    flush=True,
                )
    finally:
        capture.release()
        writer.release()

    elapsed = time.perf_counter() - started
    summary = {
        "model": str(args.model.resolve()),
        "source": str(args.source.resolve()),
        "output": str(args.output.resolve()),
        "device": str(device),
        "imgsz": args.imgsz,
        "confidence_threshold": args.conf,
        "iou_threshold": args.iou,
        "source_frames": source_frames,
        "processed_frames": processed,
        "frames_with_detections": frames_with_detections,
        "detections_by_class": dict(class_counts),
        "elapsed_seconds": round(elapsed, 3),
        "processing_fps": round(processed / elapsed, 3) if elapsed else 0.0,
        "mean_inference_ms": round(1000 * inference_seconds / processed, 3) if processed else 0.0,
    }
    summary_path = args.summary or args.output.with_suffix(".json")
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
