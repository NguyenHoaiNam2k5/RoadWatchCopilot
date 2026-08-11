"""ByteTrack-style data association between Layer 1 and Layer 2."""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
from scipy.optimize import linear_sum_assignment

from edge_agent.src.contracts import AssociatedObject, Layer1_PerceptionOutput, RawObjectDetection

BoundingBox = tuple[float, float, float, float]


class TrackState(str, Enum):
    """Lifecycle states kept internally by the tracker."""

    ACTIVE = "active"
    LOST = "lost"
    REMOVED = "removed"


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


class KalmanBoxFilter:
    """Constant-velocity Kalman filter for bbox center, width, and height."""

    def __init__(self, bbox: Sequence[float]) -> None:
        x1, y1, x2, y2 = validate_bbox(bbox)
        measurement = np.array(
            [(x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1], dtype=float
        )
        self.state = np.concatenate((measurement, np.zeros(4, dtype=float)))
        self.transition = np.eye(8, dtype=float)
        self.transition[:4, 4:] = np.eye(4, dtype=float)
        self.measurement = np.zeros((4, 8), dtype=float)
        self.measurement[:, :4] = np.eye(4, dtype=float)
        self.covariance = np.diag([10.0] * 4 + [100.0] * 4)
        self.process_noise = np.diag([1.0] * 4 + [0.01] * 4)
        self.measurement_noise = np.eye(4, dtype=float)

    @staticmethod
    def _state_to_bbox(state: np.ndarray) -> BoundingBox:
        center_x, center_y, width, height = state[:4]
        width = max(float(width), 1e-6)
        height = max(float(height), 1e-6)
        return (
            float(center_x - width / 2),
            float(center_y - height / 2),
            float(center_x + width / 2),
            float(center_y + height / 2),
        )

    def predict(self) -> BoundingBox:
        self.state = self.transition @ self.state
        self.covariance = self.transition @ self.covariance @ self.transition.T + self.process_noise
        return self._state_to_bbox(self.state)

    def update(self, bbox: Sequence[float]) -> BoundingBox:
        x1, y1, x2, y2 = validate_bbox(bbox)
        observation = np.array(
            [(x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1], dtype=float
        )
        innovation = observation - self.measurement @ self.state
        innovation_covariance = (
            self.measurement @ self.covariance @ self.measurement.T + self.measurement_noise
        )
        kalman_gain = self.covariance @ self.measurement.T @ np.linalg.inv(innovation_covariance)
        self.state = self.state + kalman_gain @ innovation
        self.covariance = (np.eye(8, dtype=float) - kalman_gain @ self.measurement) @ self.covariance
        return self._state_to_bbox(self.state)


@dataclass(slots=True)
class ActiveTrack:
    """State and motion model retained across frames for one object."""

    track_id: int
    class_name: str
    bbox: BoundingBox
    kalman_filter: KalmanBoxFilter
    age: int = 1
    hits: int = 1
    missed_frames: int = 0
    state: TrackState = TrackState.ACTIVE

    @classmethod
    def create(cls, track_id: int, class_name: str, bbox: Sequence[float]) -> ActiveTrack:
        normalized_bbox = validate_bbox(bbox)
        return cls(
            track_id=track_id,
            class_name=class_name,
            bbox=normalized_bbox,
            kalman_filter=KalmanBoxFilter(normalized_bbox),
        )

    def predict(self) -> None:
        self.bbox = self.kalman_filter.predict()
        self.age += 1

    def correct(self, bbox: Sequence[float]) -> None:
        self.bbox = self.kalman_filter.update(bbox)
        self.hits += 1
        self.missed_frames = 0
        self.state = TrackState.ACTIVE

    def mark_missed(self, max_age: int) -> None:
        self.missed_frames += 1
        self.state = (
            TrackState.LOST if self.missed_frames <= max_age else TrackState.REMOVED
        )


def build_class_aware_iou_matrix(
    tracks: Sequence[ActiveTrack], detections: Sequence[Mapping[str, Any]]
) -> list[list[float]]:
    """Build an IoU matrix, blocking associations between different classes."""
    return [
        [
            calculate_iou(track.bbox, detection["bbox"])
            if track.class_name == detection["class_name"]
            else 0.0
            for detection in detections
        ]
        for track in tracks
    ]


def hungarian_assignment(
    iou_matrix: Sequence[Sequence[float]], iou_threshold: float
) -> list[tuple[int, int]]:
    """Return globally optimal one-to-one pairs whose IoU is above threshold."""
    if len(iou_matrix) == 0 or len(iou_matrix[0]) == 0:
        return []

    scores = np.asarray(iou_matrix, dtype=float)
    invalid_cost = 1_000_000.0
    costs = np.where(scores > iou_threshold, 1.0 - scores, invalid_cost)
    row_indices, column_indices = linear_sum_assignment(costs)
    return [
        (int(row), int(column))
        for row, column in zip(row_indices, column_indices, strict=True)
        if costs[row, column] < invalid_cost
    ]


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
    """ByteTrack-style tracker using two-stage Hungarian matching and Kalman motion."""

    def __init__(
        self,
        iou_threshold: float = 0.5,
        high_confidence_threshold: float = 0.6,
        low_confidence_threshold: float = 0.1,
        new_track_threshold: float | None = None,
        max_age: int = 30,
    ) -> None:
        if not 0.0 <= iou_threshold <= 1.0:
            raise ValueError("iou_threshold must be between 0 and 1")
        if not 0.0 <= low_confidence_threshold < high_confidence_threshold <= 1.0:
            raise ValueError("confidence thresholds must satisfy 0 <= low < high <= 1")
        if new_track_threshold is None:
            new_track_threshold = high_confidence_threshold
        if not high_confidence_threshold <= new_track_threshold <= 1.0:
            raise ValueError("new_track_threshold must be between high threshold and 1")
        if max_age < 0:
            raise ValueError("max_age must be non-negative")

        self.iou_threshold = iou_threshold
        self.high_confidence_threshold = high_confidence_threshold
        self.low_confidence_threshold = low_confidence_threshold
        self.new_track_threshold = new_track_threshold
        self.max_age = max_age
        self.next_track_id = 1
        self.active_tracks: list[ActiveTrack] = []

    def reset(self) -> None:
        """Start a new independent tracking sequence."""
        self.next_track_id = 1
        self.active_tracks = []

    def _associate(
        self,
        track_indices: Sequence[int],
        detection_indices: Sequence[int],
        detections: Sequence[Mapping[str, Any]],
    ) -> tuple[list[tuple[int, int]], list[int], list[int]]:
        if not track_indices or not detection_indices:
            return [], list(track_indices), list(detection_indices)

        selected_tracks = [self.active_tracks[index] for index in track_indices]
        selected_detections = [detections[index] for index in detection_indices]
        matrix = build_class_aware_iou_matrix(selected_tracks, selected_detections)
        local_matches = hungarian_assignment(matrix, self.iou_threshold)
        matches = [
            (track_indices[track_index], detection_indices[detection_index])
            for track_index, detection_index in local_matches
        ]
        matched_tracks = {track_index for track_index, _ in matches}
        matched_detections = {detection_index for _, detection_index in matches}
        return (
            matches,
            [index for index in track_indices if index not in matched_tracks],
            [index for index in detection_indices if index not in matched_detections],
        )

    def update(self, objects: Sequence[Mapping[str, Any]]) -> list[AssociatedObject]:
        """Run high-confidence then low-confidence association for one frame."""
        detections = [_normalize_detection(detection) for detection in objects]
        for track in self.active_tracks:
            track.predict()

        high_detection_indices = [
            index
            for index, detection in enumerate(detections)
            if detection["confidence"] >= self.high_confidence_threshold
        ]
        low_detection_indices = [
            index
            for index, detection in enumerate(detections)
            if self.low_confidence_threshold
            <= detection["confidence"]
            < self.high_confidence_threshold
        ]

        high_matches, unmatched_track_indices, unmatched_high_indices = self._associate(
            list(range(len(self.active_tracks))), high_detection_indices, detections
        )
        low_matches, unmatched_track_indices, _ = self._associate(
            unmatched_track_indices, low_detection_indices, detections
        )

        matched_track_ids: dict[int, int] = {}
        for track_index, detection_index in high_matches + low_matches:
            track = self.active_tracks[track_index]
            track.correct(detections[detection_index]["bbox"])
            matched_track_ids[detection_index] = track.track_id

        for track_index in unmatched_track_indices:
            self.active_tracks[track_index].mark_missed(self.max_age)

        for detection_index in unmatched_high_indices:
            detection = detections[detection_index]
            if detection["confidence"] < self.new_track_threshold:
                continue
            track_id = self.next_track_id
            self.next_track_id += 1
            self.active_tracks.append(
                ActiveTrack.create(track_id, detection["class_name"], detection["bbox"])
            )
            matched_track_ids[detection_index] = track_id

        self.active_tracks = [
            track for track in self.active_tracks if track.state is not TrackState.REMOVED
        ]
        return [
            AssociatedObject(track_id=matched_track_ids[index], **detection)
            for index, detection in enumerate(detections)
            if index in matched_track_ids
        ]


def track_frames(
    frames: Sequence[Mapping[str, Any]],
    iou_threshold: float = 0.5,
    high_confidence_threshold: float = 0.6,
    low_confidence_threshold: float = 0.1,
    new_track_threshold: float | None = None,
    max_age: int = 30,
) -> list[dict[str, Any]]:
    """Track a chronologically ordered sequence of Layer 1 frames."""
    tracker = IoUTracker(
        iou_threshold=iou_threshold,
        high_confidence_threshold=high_confidence_threshold,
        low_confidence_threshold=low_confidence_threshold,
        new_track_threshold=new_track_threshold,
        max_age=max_age,
    )
    output_frames: list[dict[str, Any]] = []
    previous_frame_id: int | None = None

    for raw_frame in frames:
        layer1_frame = Layer1_PerceptionOutput(**dict(raw_frame))
        frame_id = layer1_frame.frame_metadata.frame_id
        if previous_frame_id is not None and frame_id <= previous_frame_id:
            raise ValueError("frames must be ordered by strictly increasing frame_id")
        previous_frame_id = frame_id

        layer1_payload = _model_to_dict(layer1_frame)
        tracked_objects = tracker.update(layer1_payload["objects"])
        output_frames.append(
            {
                "frame_metadata": layer1_payload["frame_metadata"],
                "scene_understanding": layer1_payload["scene_understanding"],
                "tracked_objects": [_model_to_dict(obj) for obj in tracked_objects],
                "lanes": layer1_payload["lanes"],
            }
        )

    return output_frames


def track_json_file(
    input_path: str | Path,
    output_path: str | Path | None = None,
    iou_threshold: float = 0.5,
    high_confidence_threshold: float = 0.6,
    low_confidence_threshold: float = 0.1,
    new_track_threshold: float | None = None,
    max_age: int = 30,
) -> list[dict[str, Any]]:
    """Read Layer 1 JSON, track all frames, and optionally write tracking JSON."""
    source_path = Path(input_path)
    with source_path.open(encoding="utf-8") as source_file:
        frames = json.load(source_file)
    if not isinstance(frames, list):
        raise ValueError("input JSON must contain a list of frames")

    tracked_frames = track_frames(
        frames,
        iou_threshold=iou_threshold,
        high_confidence_threshold=high_confidence_threshold,
        low_confidence_threshold=low_confidence_threshold,
        new_track_threshold=new_track_threshold,
        max_age=max_age,
    )
    if output_path is not None:
        destination_path = Path(output_path)
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        with destination_path.open("w", encoding="utf-8") as destination_file:
            json.dump(tracked_frames, destination_file, ensure_ascii=False, indent=2)
    return tracked_frames


def main() -> None:
    parser = argparse.ArgumentParser(description="Track Layer 1 detections with ByteTrack-style matching")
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
    parser.add_argument("--high-confidence-threshold", type=float, default=0.6)
    parser.add_argument("--low-confidence-threshold", type=float, default=0.1)
    parser.add_argument("--new-track-threshold", type=float)
    parser.add_argument("--max-age", type=int, default=30)
    args = parser.parse_args()

    tracked_frames = track_json_file(
        input_path=args.input,
        output_path=args.output,
        iou_threshold=args.iou_threshold,
        high_confidence_threshold=args.high_confidence_threshold,
        low_confidence_threshold=args.low_confidence_threshold,
        new_track_threshold=args.new_track_threshold,
        max_age=args.max_age,
    )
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
