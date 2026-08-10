"""IoU-based data association between Layer 1 perception and Layer 2 kinematics."""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

from edge_agent.src.contracts import (
    AssociatedObject,
    Layer1_PerceptionOutput,
    RawObjectDetection,
    TrackingOutput,
)

BoundingBox = tuple[float, float, float, float]


def validate_bbox(bbox: Sequence[float]) -> BoundingBox:
    """Validate and normalize a bounding box in [x1, y1, x2, y2] format."""
    if isinstance(bbox, (str, bytes)) or not isinstance(bbox, Sequence):
        raise ValueError("bbox must be a sequence in [x1, y1, x2, y2] format")
    if len(bbox) != 4:
        raise ValueError("bbox must contain exactly four coordinates")

    coordinates: list[float] = []
    for coordinate in bbox:
        if isinstance(coordinate, bool):
            raise ValueError("bbox coordinates must be finite numbers")
        try:
            value = float(coordinate)
        except (TypeError, ValueError) as exc:
            raise ValueError("bbox coordinates must be finite numbers") from exc
        if not math.isfinite(value):
            raise ValueError("bbox coordinates must be finite numbers")
        coordinates.append(value)

    x1, y1, x2, y2 = coordinates
    if x2 <= x1 or y2 <= y1:
        raise ValueError("bbox must satisfy x2 > x1 and y2 > y1")
    return x1, y1, x2, y2


def calculate_iou(first_bbox: Sequence[float], second_bbox: Sequence[float]) -> float:
    """Calculate Intersection over Union for two valid bounding boxes."""
    first_x1, first_y1, first_x2, first_y2 = validate_bbox(first_bbox)
    second_x1, second_y1, second_x2, second_y2 = validate_bbox(second_bbox)

    intersection_width = max(0.0, min(first_x2, second_x2) - max(first_x1, second_x1))
    intersection_height = max(0.0, min(first_y2, second_y2) - max(first_y1, second_y1))
    intersection_area = intersection_width * intersection_height

    first_area = (first_x2 - first_x1) * (first_y2 - first_y1)
    second_area = (second_x2 - second_x1) * (second_y2 - second_y1)
    union_area = first_area + second_area - intersection_area
    return intersection_area / union_area if union_area > 0.0 else 0.0


@dataclass(frozen=True, slots=True)
class ActiveTrack:
    """Latest observed state of a track used for the next frame association."""

    track_id: int
    class_name: str
    bbox: BoundingBox


def build_class_aware_iou_matrix(
    tracks: Sequence[ActiveTrack], detections: Sequence[Mapping[str, Any]]
) -> list[list[float]]:
    """Build an IoU matrix, blocking associations between different classes."""
    matrix: list[list[float]] = []
    for track in tracks:
        row: list[float] = []
        for detection in detections:
            if track.class_name != detection["class_name"]:
                row.append(0.0)
            else:
                row.append(calculate_iou(track.bbox, detection["bbox"]))
        matrix.append(row)
    return matrix


def _model_to_dict(model: Any) -> dict[str, Any]:
    """Serialize both Pydantic v1 and v2 models without deprecated calls."""
    if hasattr(model, "model_dump"):
        return model.model_dump()
    return model.dict()


def _normalize_detection(detection: Mapping[str, Any]) -> dict[str, Any]:
    model = RawObjectDetection(**dict(detection))
    normalized = _model_to_dict(model)
    normalized["bbox"] = list(validate_bbox(normalized["bbox"]))
    return normalized


class IoUTracker:
    """Stateful, class-aware IoU tracker with greedy one-to-one matching."""

    def __init__(self, iou_threshold: float = 0.5) -> None:
        if not 0.0 <= iou_threshold <= 1.0:
            raise ValueError("iou_threshold must be between 0 and 1")
        self.iou_threshold = iou_threshold
        self.next_track_id = 1
        self.active_tracks: list[ActiveTrack] = []

    def reset(self) -> None:
        """Start a new independent tracking sequence."""
        self.next_track_id = 1
        self.active_tracks = []

    def update(self, objects: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
        """Associate one frame of detections and return objects carrying track IDs."""
        detections = [_normalize_detection(detection) for detection in objects]
        iou_matrix = build_class_aware_iou_matrix(self.active_tracks, detections)

        candidates = [
            (score, track_index, detection_index)
            for track_index, row in enumerate(iou_matrix)
            for detection_index, score in enumerate(row)
            if score > self.iou_threshold
        ]
        candidates.sort(
            key=lambda item: (-item[0], self.active_tracks[item[1]].track_id, item[2])
        )

        used_tracks: set[int] = set()
        used_detections: set[int] = set()
        matched_track_ids: dict[int, int] = {}
        for _, track_index, detection_index in candidates:
            if track_index in used_tracks or detection_index in used_detections:
                continue
            used_tracks.add(track_index)
            used_detections.add(detection_index)
            matched_track_ids[detection_index] = self.active_tracks[track_index].track_id

        tracked_objects: list[dict[str, Any]] = []
        next_active_tracks: list[ActiveTrack] = []
        for detection_index, detection in enumerate(detections):
            track_id = matched_track_ids.get(detection_index)
            if track_id is None:
                track_id = self.next_track_id
                self.next_track_id += 1

            associated = AssociatedObject(track_id=track_id, **detection)
            tracked_object = _model_to_dict(associated)
            tracked_objects.append(tracked_object)
            next_active_tracks.append(
                ActiveTrack(
                    track_id=track_id,
                    class_name=associated.class_name,
                    bbox=validate_bbox(associated.bbox),
                )
            )

        # Must-have lifecycle: unmatched tracks expire after the immediately following frame.
        self.active_tracks = next_active_tracks
        return tracked_objects


def track_frames(frames: Sequence[Mapping[str, Any]], iou_threshold: float = 0.5) -> list[dict[str, Any]]:
    """Track a chronologically ordered sequence of Layer 1 frames."""
    tracker = IoUTracker(iou_threshold=iou_threshold)
    output_frames: list[dict[str, Any]] = []
    previous_frame_id: int | None = None

    for raw_frame in frames:
        layer1_frame = Layer1_PerceptionOutput(**dict(raw_frame))
        frame_id = layer1_frame.frame_metadata.frame_id
        if previous_frame_id is not None and frame_id <= previous_frame_id:
            raise ValueError("frames must be ordered by strictly increasing frame_id")
        previous_frame_id = frame_id

        tracked_objects = tracker.update(_model_to_dict(layer1_frame)["objects"])
        tracking_output = TrackingOutput(
            frame_metadata=layer1_frame.frame_metadata,
            scene_understanding=layer1_frame.scene_understanding,
            tracked_objects=tracked_objects,
            lanes=layer1_frame.lanes,
        )
        output_frames.append(_model_to_dict(tracking_output))

    return output_frames


def track_json_file(
    input_path: str | Path,
    output_path: str | Path | None = None,
    iou_threshold: float = 0.5,
) -> list[dict[str, Any]]:
    """Read Layer 1 JSON, track all frames, and optionally write tracking JSON."""
    source_path = Path(input_path)
    with source_path.open(encoding="utf-8") as source_file:
        frames = json.load(source_file)
    if not isinstance(frames, list):
        raise ValueError("input JSON must contain a list of frames")

    tracked_frames = track_frames(frames, iou_threshold=iou_threshold)
    if output_path is not None:
        destination_path = Path(output_path)
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        with destination_path.open("w", encoding="utf-8") as destination_file:
            json.dump(tracked_frames, destination_file, ensure_ascii=False, indent=2)
    return tracked_frames


def main() -> None:
    parser = argparse.ArgumentParser(description="Track Layer 1 detections with class-aware IoU matching")
    parser.add_argument(
        "--input",
        default="data/mock/L1_out_scenario_approaching_car.json",
        help="Path to the Layer 1 JSON array",
    )
    parser.add_argument(
        "--output",
        default="data/mock/L1_out_scenario_approaching_car_tracked.json",
        help="Path for the tracking output JSON",
    )
    parser.add_argument("--iou-threshold", type=float, default=0.5)
    args = parser.parse_args()

    tracked_frames = track_json_file(args.input, args.output, args.iou_threshold)
    track_ids = sorted(
        {
            tracked_object["track_id"]
            for frame in tracked_frames
            for tracked_object in frame["tracked_objects"]
        }
    )
    print(f"Tracked {len(tracked_frames)} frames; track IDs: {track_ids}; output: {args.output}")


if __name__ == "__main__":
    main()
