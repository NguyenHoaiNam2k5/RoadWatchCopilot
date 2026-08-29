"""Ego-lane assignment and predictive cut-in detection for tracked objects."""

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
Edge = tuple[Point, Point]
GEOMETRY_EPSILON = 1e-9
NO_LINE_CROSSING_TLC = 99.9
DEFAULT_TLC_WARNING_SECONDS = 1.5
DEFAULT_LATERAL_VELOCITY_SMOOTHING = 0.3
DEFAULT_MAX_ABS_LATERAL_VELOCITY = 2_000.0


@dataclass(frozen=True, slots=True)
class PreparedPolygon:
    """Polygon with precomputed edges and bounds for repeated point queries."""

    vertices: tuple[Point, ...]
    edges: tuple[Edge, ...]
    min_x: float
    max_x: float
    min_y: float
    max_y: float

    @classmethod
    def create(cls, polygon: Sequence[Point]) -> PreparedPolygon:
        if len(polygon) < 3:
            raise ValueError("polygon must contain at least three points")
        vertices = tuple(
            _finite_point(vertex, f"polygon[{index}]")
            for index, vertex in enumerate(polygon)
        )
        if abs(_polygon_signed_area(vertices)) <= GEOMETRY_EPSILON:
            raise ValueError("polygon must have a non-zero area")
        edges = tuple(zip(vertices, vertices[1:] + vertices[:1]))
        x_coordinates = [point[0] for point in vertices]
        y_coordinates = [point[1] for point in vertices]
        return cls(
            vertices=vertices,
            edges=edges,
            min_x=min(x_coordinates),
            max_x=max(x_coordinates),
            min_y=min(y_coordinates),
            max_y=max(y_coordinates),
        )

    def contains(self, point: Point) -> bool:
        """Ray-cast one point, treating polygon boundaries as inside."""
        point_x, point_y = _finite_point(point, "point")
        if not (
            self.min_x - GEOMETRY_EPSILON
            <= point_x
            <= self.max_x + GEOMETRY_EPSILON
            and self.min_y - GEOMETRY_EPSILON
            <= point_y
            <= self.max_y + GEOMETRY_EPSILON
        ):
            return False

        inside = False
        for (start_x, start_y), (end_x, end_y) in self.edges:
            if _point_on_segment(
                (point_x, point_y),
                (start_x, start_y),
                (end_x, end_y),
            ):
                return True
            if (start_y > point_y) != (end_y > point_y):
                intersection_x = start_x + (
                    (point_y - start_y)
                    * (end_x - start_x)
                    / (end_y - start_y)
                )
                if point_x < intersection_x:
                    inside = not inside
        return inside


@dataclass(frozen=True, slots=True)
class PreparedLaneGeometry:
    """Normalized lane boundaries and their prepared ego-lane polygon."""

    left_lane: tuple[Point, ...]
    right_lane: tuple[Point, ...]
    polygon: PreparedPolygon


@dataclass(frozen=True, slots=True)
class LaneAssignment:
    """Lane membership, TLC, and cut-in result for one tracked object."""

    footprint: Point
    is_in_ego_lane: bool
    is_actual_cut_in: bool
    is_predictive_cut_in: bool
    is_cut_in: bool
    lateral_velocity_x: float
    tlc: float


@dataclass(slots=True)
class _CutInTrackState:
    was_inside_ego_lane: bool
    timestamp: float
    footprint_x: float
    observation_count: int = 1
    filtered_lateral_velocity_x: float = 0.0


class CutInDetector:
    """Track lane membership and predict imminent line crossing per track ID."""

    def __init__(
        self,
        tlc_warning_seconds: float = DEFAULT_TLC_WARNING_SECONDS,
        lateral_velocity_smoothing: float = DEFAULT_LATERAL_VELOCITY_SMOOTHING,
        max_abs_lateral_velocity: float = DEFAULT_MAX_ABS_LATERAL_VELOCITY,
    ) -> None:
        self.tlc_warning_seconds = _positive_number(
            tlc_warning_seconds, "tlc_warning_seconds"
        )
        lateral_velocity_smoothing = _finite_number(
            lateral_velocity_smoothing, "lateral_velocity_smoothing"
        )
        if not 0.0 < lateral_velocity_smoothing <= 1.0:
            raise ValueError(
                "lateral_velocity_smoothing must satisfy 0 < value <= 1"
            )
        self.lateral_velocity_smoothing = lateral_velocity_smoothing
        self.max_abs_lateral_velocity = _positive_number(
            max_abs_lateral_velocity, "max_abs_lateral_velocity"
        )
        self.track_states: dict[int, _CutInTrackState] = {}
        self._cached_lane_key: tuple[tuple[Point, ...], tuple[Point, ...]] | None = None
        self._cached_lane_geometry: PreparedLaneGeometry | None = None

    def reset(self) -> None:
        """Discard track and geometry state before an independent sequence."""
        self.track_states.clear()
        self._cached_lane_key = None
        self._cached_lane_geometry = None

    def prepare_lane_geometry(
        self,
        left_lane: Sequence[Sequence[float]],
        right_lane: Sequence[Sequence[float]],
    ) -> PreparedLaneGeometry:
        """Normalize/cache lane geometry once for all objects in a frame."""
        normalized_left = tuple(_normalize_lane_line(left_lane, "left_lane"))
        normalized_right = tuple(_normalize_lane_line(right_lane, "right_lane"))
        lane_key = normalized_left, normalized_right
        if lane_key != self._cached_lane_key:
            polygon_vertices = normalized_left + tuple(reversed(normalized_right))
            self._cached_lane_geometry = PreparedLaneGeometry(
                left_lane=normalized_left,
                right_lane=normalized_right,
                polygon=PreparedPolygon.create(polygon_vertices),
            )
            self._cached_lane_key = lane_key
        assert self._cached_lane_geometry is not None
        return self._cached_lane_geometry

    def update(
        self,
        track_id: int,
        bbox: Sequence[float],
        timestamp: float,
        left_lane: Sequence[Sequence[float]],
        right_lane: Sequence[Sequence[float]],
    ) -> LaneAssignment:
        geometry = self.prepare_lane_geometry(left_lane, right_lane)
        return self.update_prepared(track_id, bbox, timestamp, geometry)

    def update_prepared(
        self,
        track_id: int,
        bbox: Sequence[float],
        timestamp: float,
        geometry: PreparedLaneGeometry,
    ) -> LaneAssignment:
        """Assign a track and calculate actual/predictive cut-in state."""
        track_id = _positive_track_id(track_id)
        timestamp = _finite_number(timestamp, "timestamp")
        x1, _, x2, y2 = validate_bbox(bbox)
        footprint = (x1 + x2) / 2.0, y2
        is_in_ego_lane = geometry.polygon.contains(footprint)

        state = self.track_states.get(track_id)
        lateral_velocity_x = self._update_lateral_velocity(
            state, footprint[0], timestamp, track_id
        )
        is_actual_cut_in = (
            state is not None
            and state.was_inside_ego_lane is False
            and is_in_ego_lane
        )
        tlc = _calculate_tlc(
            bbox_left_x=x1,
            bbox_right_x=x2,
            footprint=footprint,
            is_in_ego_lane=is_in_ego_lane,
            lateral_velocity_x=lateral_velocity_x,
            geometry=geometry,
        )
        is_predictive_cut_in = (
            not is_in_ego_lane
            and state is not None
            and 0.0 <= tlc < self.tlc_warning_seconds
        )

        if state is None:
            self.track_states[track_id] = _CutInTrackState(
                was_inside_ego_lane=is_in_ego_lane,
                timestamp=timestamp,
                footprint_x=footprint[0],
            )
        else:
            state.was_inside_ego_lane = is_in_ego_lane

        return LaneAssignment(
            footprint=footprint,
            is_in_ego_lane=is_in_ego_lane,
            is_actual_cut_in=is_actual_cut_in,
            is_predictive_cut_in=is_predictive_cut_in,
            is_cut_in=is_actual_cut_in or is_predictive_cut_in,
            lateral_velocity_x=lateral_velocity_x,
            tlc=tlc,
        )

    def _update_lateral_velocity(
        self,
        state: _CutInTrackState | None,
        footprint_x: float,
        timestamp: float,
        track_id: int,
    ) -> float:
        if state is None:
            return 0.0
        delta_t = timestamp - state.timestamp
        if delta_t <= 0.0:
            raise ValueError(f"timestamp must increase for track_id {track_id}")
        raw_velocity = (footprint_x - state.footprint_x) / delta_t
        clipped_velocity = max(
            -self.max_abs_lateral_velocity,
            min(raw_velocity, self.max_abs_lateral_velocity),
        )
        if state.observation_count == 1:
            filtered_velocity = clipped_velocity
        else:
            alpha = self.lateral_velocity_smoothing
            filtered_velocity = (
                alpha * clipped_velocity
                + (1.0 - alpha) * state.filtered_lateral_velocity_x
            )
        state.timestamp = timestamp
        state.footprint_x = footprint_x
        state.observation_count += 1
        state.filtered_lateral_velocity_x = filtered_velocity
        return filtered_velocity


def bbox_bottom_center(bbox: Sequence[float]) -> Point:
    x1, _, x2, y2 = validate_bbox(bbox)
    return (x1 + x2) / 2.0, y2


def build_ego_lane_polygon(
    left_lane: Sequence[Sequence[float]],
    right_lane: Sequence[Sequence[float]],
) -> list[Point]:
    normalized_left = _normalize_lane_line(left_lane, "left_lane")
    normalized_right = _normalize_lane_line(right_lane, "right_lane")
    polygon = normalized_left + list(reversed(normalized_right))
    PreparedPolygon.create(polygon)
    return polygon


def point_in_polygon(point: Point, polygon: Sequence[Point]) -> bool:
    """Optimized point-in-polygon query with boundary inclusion."""
    return PreparedPolygon.create(polygon).contains(point)


def detect_cut_in_frames(
    frames: Sequence[Mapping[str, Any]],
    tlc_warning_seconds: float = DEFAULT_TLC_WARNING_SECONDS,
    lateral_velocity_smoothing: float = DEFAULT_LATERAL_VELOCITY_SMOOTHING,
    max_abs_lateral_velocity: float = DEFAULT_MAX_ABS_LATERAL_VELOCITY,
) -> list[dict[str, Any]]:
    """Add lane-assignment and predictive cut-in data without mutating input."""
    if isinstance(frames, (str, bytes)) or not isinstance(frames, Sequence):
        raise ValueError("frames must be a sequence")
    detector = CutInDetector(
        tlc_warning_seconds=tlc_warning_seconds,
        lateral_velocity_smoothing=lateral_velocity_smoothing,
        max_abs_lateral_velocity=max_abs_lateral_velocity,
    )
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
        timestamp = _finite_number(metadata.get("timestamp"), "timestamp")

        lanes = frame.get("lanes")
        if not isinstance(lanes, Mapping):
            raise ValueError("lanes must be an object")
        geometry = detector.prepare_lane_geometry(
            lanes.get("left_lane"), lanes.get("right_lane")
        )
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
            assignment = detector.update_prepared(
                track_id,
                tracked_object.get("bbox"),
                timestamp,
                geometry,
            )
            existing_kinematics = tracked_object.get("kinematics", {})
            if not isinstance(existing_kinematics, Mapping):
                raise ValueError("kinematics must be an object when present")
            kinematics = dict(existing_kinematics)
            kinematics.update(
                {
                    "lateral_velocity_x": assignment.lateral_velocity_x,
                    "tlc": assignment.tlc,
                    "is_predictive_cut_in": assignment.is_predictive_cut_in,
                    "is_cut_in": assignment.is_cut_in,
                }
            )
            tracked_object["kinematics"] = kinematics
        output_frames.append(frame)
    return output_frames


def detect_cut_in_json_file(
    input_path: str | Path,
    output_path: str | Path | None = None,
    tlc_warning_seconds: float = DEFAULT_TLC_WARNING_SECONDS,
    lateral_velocity_smoothing: float = DEFAULT_LATERAL_VELOCITY_SMOOTHING,
    max_abs_lateral_velocity: float = DEFAULT_MAX_ABS_LATERAL_VELOCITY,
) -> list[dict[str, Any]]:
    source_path = Path(input_path)
    with source_path.open(encoding="utf-8") as source_file:
        frames = json.load(source_file)
    output_frames = detect_cut_in_frames(
        frames,
        tlc_warning_seconds=tlc_warning_seconds,
        lateral_velocity_smoothing=lateral_velocity_smoothing,
        max_abs_lateral_velocity=max_abs_lateral_velocity,
    )
    if output_path is not None:
        destination_path = Path(output_path)
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        with destination_path.open("w", encoding="utf-8") as destination_file:
            json.dump(output_frames, destination_file, ensure_ascii=False, indent=2)
    return output_frames


def _calculate_tlc(
    bbox_left_x: float,
    bbox_right_x: float,
    footprint: Point,
    is_in_ego_lane: bool,
    lateral_velocity_x: float,
    geometry: PreparedLaneGeometry,
) -> float:
    if is_in_ego_lane:
        return NO_LINE_CROSSING_TLC
    left_boundary_x = _polyline_x_at_y(
        geometry.left_lane, footprint[1], footprint[0]
    )
    right_boundary_x = _polyline_x_at_y(
        geometry.right_lane, footprint[1], footprint[0]
    )
    if left_boundary_x is None or right_boundary_x is None:
        return NO_LINE_CROSSING_TLC
    corridor_left_x, corridor_right_x = sorted(
        (left_boundary_x, right_boundary_x)
    )
    if footprint[0] < corridor_left_x and lateral_velocity_x > 0.0:
        distance = max(0.0, corridor_left_x - bbox_right_x)
        return min(distance / lateral_velocity_x, NO_LINE_CROSSING_TLC)
    if footprint[0] > corridor_right_x and lateral_velocity_x < 0.0:
        distance = max(0.0, bbox_left_x - corridor_right_x)
        return min(distance / abs(lateral_velocity_x), NO_LINE_CROSSING_TLC)
    return NO_LINE_CROSSING_TLC


def _polyline_x_at_y(
    line: Sequence[Point], y_coordinate: float, reference_x: float
) -> float | None:
    intersections: list[float] = []
    for (start_x, start_y), (end_x, end_y) in zip(line, line[1:]):
        if not (
            min(start_y, end_y) - GEOMETRY_EPSILON
            <= y_coordinate
            <= max(start_y, end_y) + GEOMETRY_EPSILON
        ):
            continue
        if abs(end_y - start_y) <= GEOMETRY_EPSILON:
            intersections.extend((start_x, end_x))
        else:
            ratio = (y_coordinate - start_y) / (end_y - start_y)
            intersections.append(start_x + ratio * (end_x - start_x))
    if not intersections:
        return None
    return min(intersections, key=lambda x_coordinate: abs(x_coordinate - reference_x))


def _normalize_lane_line(lane_line: Any, name: str) -> list[Point]:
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


def _positive_number(value: Any, name: str) -> float:
    number = _finite_number(value, name)
    if number <= 0.0:
        raise ValueError(f"{name} must be positive")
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
    segment_scale = max(abs(end_x - start_x), abs(end_y - start_y), 1.0)
    if abs(cross_product) > GEOMETRY_EPSILON * segment_scale:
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
        description="Assign ego lane and predict cut-ins from lateral motion"
    )
    parser.add_argument(
        "--input",
        default="data/mock/L1_out_scenario_approaching_car_tracked.json",
    )
    parser.add_argument(
        "--output",
        default="data/mock/L2_cut_in_intermediate.json",
    )
    parser.add_argument("--tlc-warning-seconds", type=float, default=1.5)
    parser.add_argument("--lateral-velocity-smoothing", type=float, default=0.3)
    parser.add_argument("--max-abs-lateral-velocity", type=float, default=2_000.0)
    args = parser.parse_args()
    output_frames = detect_cut_in_json_file(
        args.input,
        args.output,
        tlc_warning_seconds=args.tlc_warning_seconds,
        lateral_velocity_smoothing=args.lateral_velocity_smoothing,
        max_abs_lateral_velocity=args.max_abs_lateral_velocity,
    )
    predictive_events = sum(
        obj["kinematics"]["is_predictive_cut_in"]
        for frame in output_frames
        for obj in frame["tracked_objects"]
    )
    cut_in_events = sum(
        obj["kinematics"]["is_cut_in"]
        for frame in output_frames
        for obj in frame["tracked_objects"]
    )
    print(
        f"Processed {len(output_frames)} frames; cut-in flags: {cut_in_events}; "
        f"predictive flags: {predictive_events}; output: {args.output}"
    )


if __name__ == "__main__":
    main()
