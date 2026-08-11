"""Assign tracked objects to the ego lane and detect outside-to-inside cut-ins."""

from __future__ import annotations

import argparse
import json
import math
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

from edge_agent.src.Layer2.iou_tracker import validate_bbox

Point = tuple[float, float]
GEOMETRY_EPSILON = 1e-9


@dataclass(frozen=True, slots=True)
class LaneAssignment:
    """Ego-lane membership and transition result for one tracked object."""

    footprint: Point
    is_in_ego_lane: bool
    is_cut_in: bool


class CutInDetector:
    """Keep previous lane membership independently for every track ID."""

    def __init__(self) -> None:
        self.previous_lane_membership: dict[int, bool] = {}

    def reset(self) -> None:
        """Discard state before processing an independent video sequence."""
        self.previous_lane_membership.clear()

    def update(
        self,
        track_id: int,
        bbox: Sequence[float],
        left_lane: Sequence[Sequence[float]],
        right_lane: Sequence[Sequence[float]],
    ) -> LaneAssignment:
        """Assign one object and flag the exact outside-to-inside transition."""
        track_id = _positive_track_id(track_id)
        footprint = bbox_bottom_center(bbox)
        ego_lane_polygon = build_ego_lane_polygon(left_lane, right_lane)
        is_in_ego_lane = point_in_polygon(footprint, ego_lane_polygon)

        previous_membership = self.previous_lane_membership.get(track_id)
        is_cut_in = previous_membership is False and is_in_ego_lane
        self.previous_lane_membership[track_id] = is_in_ego_lane

        return LaneAssignment(
            footprint=footprint,
            is_in_ego_lane=is_in_ego_lane,
            is_cut_in=is_cut_in,
        )


def bbox_bottom_center(bbox: Sequence[float]) -> Point:
    """Return the road-contact footprint at the center of a bbox bottom edge."""
    x1, _, x2, y2 = validate_bbox(bbox)
    return (x1 + x2) / 2.0, y2


def build_ego_lane_polygon(
    left_lane: Sequence[Sequence[float]],
    right_lane: Sequence[Sequence[float]],
) -> list[Point]:
    """Join same-direction left/right lane polylines into one closed corridor."""
    normalized_left = _normalize_lane_line(left_lane, "left_lane")
    normalized_right = _normalize_lane_line(right_lane, "right_lane")
    polygon = normalized_left + list(reversed(normalized_right))
    if abs(_polygon_signed_area(polygon)) <= GEOMETRY_EPSILON:
        raise ValueError("ego lane polygon must have a non-zero area")
    return polygon


def point_in_polygon(point: Point, polygon: Sequence[Point]) -> bool:
    """Return whether a point is inside or exactly on a polygon boundary."""
    if len(polygon) < 3:
        raise ValueError("polygon must contain at least three points")
    point_x, point_y = _finite_point(point, "point")
    normalized_polygon = [
        _finite_point(vertex, f"polygon[{index}]")
        for index, vertex in enumerate(polygon)
    ]

    inside = False
    previous_x, previous_y = normalized_polygon[-1]
    for current_x, current_y in normalized_polygon:
        if _point_on_segment(
            (point_x, point_y),
            (previous_x, previous_y),
            (current_x, current_y),
        ):
            return True

        crosses_horizontal_ray = (current_y > point_y) != (previous_y > point_y)
        if crosses_horizontal_ray:
            intersection_x = current_x + (
                (point_y - current_y)
                * (previous_x - current_x)
                / (previous_y - current_y)
            )
            if point_x < intersection_x:
                inside = not inside
        previous_x, previous_y = current_x, current_y

    return inside


def detect_cut_in_frames(
    frames: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Add ``kinematics.is_cut_in`` to tracked frames without mutating input."""
    if isinstance(frames, (str, bytes)) or not isinstance(frames, Sequence):
        raise ValueError("frames must be a sequence")

    detector = CutInDetector()
    output_frames: list[dict[str, Any]] = []
    previous_frame_id: int | None = None

    for raw_frame in frames:
        if not isinstance(raw_frame, Mapping):
            raise ValueError("each frame must be an object")
        frame = deepcopy(dict(raw_frame))
        metadata = frame.get("frame_metadata")
        if not isinstance(metadata, Mapping):
            raise ValueError("frame_metadata must be an object")
        frame_id = metadata.get("frame_id")
        if isinstance(frame_id, bool) or not isinstance(frame_id, int):
            raise ValueError("frame_id must be an integer")
        if previous_frame_id is not None and frame_id <= previous_frame_id:
            raise ValueError("frames must be ordered by strictly increasing frame_id")
        previous_frame_id = frame_id

        lanes = frame.get("lanes")
        if not isinstance(lanes, Mapping):
            raise ValueError("lanes must be an object")
        left_lane = lanes.get("left_lane")
        right_lane = lanes.get("right_lane")

        tracked_objects = frame.get("tracked_objects")
        if (
            isinstance(tracked_objects, (str, bytes))
            or not isinstance(tracked_objects, Sequence)
        ):
            raise ValueError("tracked_objects must be a sequence")

        seen_track_ids: set[int] = set()
        for tracked_object in tracked_objects:
            if not isinstance(tracked_object, dict):
                raise ValueError("each tracked object must be an object")
            track_id = _positive_track_id(tracked_object.get("track_id"))
            if track_id in seen_track_ids:
                raise ValueError(f"duplicate track_id {track_id} in frame {frame_id}")
            seen_track_ids.add(track_id)

            assignment = detector.update(
                track_id=track_id,
                bbox=tracked_object.get("bbox"),
                left_lane=left_lane,
                right_lane=right_lane,
            )
            existing_kinematics = tracked_object.get("kinematics", {})
            if not isinstance(existing_kinematics, Mapping):
                raise ValueError("kinematics must be an object when present")
            kinematics = dict(existing_kinematics)
            kinematics["is_cut_in"] = assignment.is_cut_in
            tracked_object["kinematics"] = kinematics

        output_frames.append(frame)

    return output_frames


def detect_cut_in_json_file(
    input_path: str | Path,
    output_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Read tracked frames, detect cut-ins, and optionally write enriched JSON."""
    source_path = Path(input_path)
    with source_path.open(encoding="utf-8") as source_file:
        frames = json.load(source_file)

    output_frames = detect_cut_in_frames(frames)
    if output_path is not None:
        destination_path = Path(output_path)
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        with destination_path.open("w", encoding="utf-8") as destination_file:
            json.dump(output_frames, destination_file, ensure_ascii=False, indent=2)
    return output_frames


def _normalize_lane_line(
    lane_line: Any,
    name: str,
) -> list[Point]:
    if (
        isinstance(lane_line, (str, bytes))
        or not isinstance(lane_line, Sequence)
        or len(lane_line) < 2
    ):
        raise ValueError(f"{name} must contain at least two points")
    return [
        _finite_point(point, f"{name}[{index}]")
        for index, point in enumerate(lane_line)
    ]


def _finite_point(point: Any, name: str) -> Point:
    if (
        isinstance(point, (str, bytes))
        or not isinstance(point, Sequence)
        or len(point) != 2
    ):
        raise ValueError(f"{name} must contain exactly two coordinates")
    return _finite_number(point[0], f"{name}.x"), _finite_number(
        point[1], f"{name}.y"
    )


def _finite_number(value: Any, name: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name} must be a finite number")
    return number


def _positive_track_id(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("track_id must be a positive integer")
    return value


def _point_on_segment(point: Point, start: Point, end: Point) -> bool:
    point_x, point_y = point
    start_x, start_y = start
    end_x, end_y = end
    cross_product = (point_x - start_x) * (end_y - start_y) - (
        point_y - start_y
    ) * (end_x - start_x)
    if abs(cross_product) > GEOMETRY_EPSILON:
        return False
    return (
        min(start_x, end_x) - GEOMETRY_EPSILON
        <= point_x
        <= max(start_x, end_x) + GEOMETRY_EPSILON
        and min(start_y, end_y) - GEOMETRY_EPSILON
        <= point_y
        <= max(start_y, end_y) + GEOMETRY_EPSILON
    )


def _polygon_signed_area(polygon: Sequence[Point]) -> float:
    return 0.5 * sum(
        first_x * second_y - second_x * first_y
        for (first_x, first_y), (second_x, second_y) in zip(
            polygon, polygon[1:] + polygon[:1]
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Assign tracked objects to the ego lane and detect cut-ins"
    )
    parser.add_argument(
        "--input",
        default="data/mock/L1_out_scenario_approaching_car_tracked.json",
        help="Tracked JSON containing track_id, bbox, and lane lines",
    )
    parser.add_argument(
        "--output",
        default="data/mock/L2_cut_in_intermediate.json",
        help="Path for JSON enriched with kinematics.is_cut_in",
    )
    args = parser.parse_args()

    output_frames = detect_cut_in_json_file(args.input, args.output)
    cut_in_events = sum(
        tracked_object["kinematics"]["is_cut_in"]
        for frame in output_frames
        for tracked_object in frame["tracked_objects"]
    )
    print(
        f"Processed {len(output_frames)} frames; cut-in events: {cut_in_events}; "
        f"output: {args.output}"
    )


if __name__ == "__main__":
    main()
