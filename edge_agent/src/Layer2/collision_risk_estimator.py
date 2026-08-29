"""Calculate time-to-collision and hazard level at the end of Layer 2."""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Mapping, Sequence

from edge_agent.src.contracts import KinematicsState, Layer2_KinematicsOutput

HazardLevel = Literal["safe", "warning", "critical"]

CRITICAL_TTC_SECONDS = 1.0
WARNING_TTC_SECONDS = 2.5
NO_COLLISION_TTC_SECONDS = 99.9
ACCELERATION_EPSILON = 1e-3
DEFAULT_ACCELERATION_SMOOTHING = 0.2
DEFAULT_MAX_ABS_ACCELERATION = 20.0


@dataclass(frozen=True, slots=True)
class CollisionRiskEstimate:
    """Physical TTC and its corresponding three-level hazard classification."""

    ttc: float
    hazard_level: HazardLevel


@dataclass(slots=True)
class _AccelerationTrackState:
    timestamp: float
    velocity_z: float
    observation_count: int = 1
    filtered_acceleration_z: float = 0.0


class RelativeAccelerationEstimator:
    """Estimate smoothed relative acceleration independently for every track."""

    def __init__(
        self,
        smoothing_factor: float = DEFAULT_ACCELERATION_SMOOTHING,
        max_abs_acceleration: float = DEFAULT_MAX_ABS_ACCELERATION,
    ) -> None:
        smoothing_factor = _finite_number(smoothing_factor, "smoothing_factor")
        max_abs_acceleration = _finite_number(
            max_abs_acceleration, "max_abs_acceleration"
        )
        if not 0.0 < smoothing_factor <= 1.0:
            raise ValueError("smoothing_factor must satisfy 0 < value <= 1")
        if max_abs_acceleration <= 0.0:
            raise ValueError("max_abs_acceleration must be positive")
        self.smoothing_factor = smoothing_factor
        self.max_abs_acceleration = max_abs_acceleration
        self.track_states: dict[int, _AccelerationTrackState] = {}

    def update(
        self,
        track_id: int,
        velocity_z: float,
        timestamp: float,
    ) -> float:
        """Return EMA-filtered acceleration in m/s^2 for one track observation."""
        track_id = _positive_track_id(track_id)
        velocity_z = _finite_number(velocity_z, "relative_velocity_z")
        timestamp = _finite_number(timestamp, "timestamp")
        state = self.track_states.get(track_id)
        if state is None:
            self.track_states[track_id] = _AccelerationTrackState(
                timestamp=timestamp,
                velocity_z=velocity_z,
            )
            return 0.0

        delta_t = timestamp - state.timestamp
        if delta_t <= 0.0:
            raise ValueError(f"timestamp must increase for track_id {track_id}")

        # Momentum's first value is a warm-up zero. The second observation is
        # the acceleration baseline, not a real 0 -> V change in one frame.
        if state.observation_count == 1:
            state.timestamp = timestamp
            state.velocity_z = velocity_z
            state.observation_count = 2
            return 0.0

        raw_acceleration = (velocity_z - state.velocity_z) / delta_t
        clipped_acceleration = max(
            -self.max_abs_acceleration,
            min(raw_acceleration, self.max_abs_acceleration),
        )
        if state.observation_count == 2:
            filtered_acceleration = clipped_acceleration
        else:
            alpha = self.smoothing_factor
            filtered_acceleration = (
                alpha * clipped_acceleration
                + (1.0 - alpha) * state.filtered_acceleration_z
            )

        state.timestamp = timestamp
        state.velocity_z = velocity_z
        state.observation_count += 1
        state.filtered_acceleration_z = filtered_acceleration
        return filtered_acceleration


def estimate_collision_risk(
    depth_z: float,
    relative_velocity_z: float,
    relative_acceleration_z: float = 0.0,
) -> CollisionRiskEstimate:
    """Calculate kinematic TTC from relative depth, velocity, and acceleration.

    Solves ``Z + V*t + 0.5*A*t^2 = 0`` and selects the smallest non-negative
    real root. Near-zero acceleration falls back to constant-velocity TTC.
    """
    depth_z = _finite_number(depth_z, "depth_z")
    relative_velocity_z = _finite_number(
        relative_velocity_z, "relative_velocity_z"
    )
    relative_acceleration_z = _finite_number(
        relative_acceleration_z, "relative_acceleration_z"
    )
    if depth_z < 0.0:
        raise ValueError("depth_z must be non-negative")

    if depth_z == 0.0:
        ttc = 0.0
    elif abs(relative_acceleration_z) < ACCELERATION_EPSILON:
        # Constant-velocity fallback also handles divide-by-zero explicitly.
        if relative_velocity_z >= 0.0:
            ttc = NO_COLLISION_TTC_SECONDS
        else:
            ttc = min(
                depth_z / abs(relative_velocity_z), NO_COLLISION_TTC_SECONDS
            )
    else:
        discriminant = relative_velocity_z**2 - (
            2.0 * relative_acceleration_z * depth_z
        )
        discriminant_tolerance = 1e-12 * max(
            relative_velocity_z**2,
            abs(2.0 * relative_acceleration_z * depth_z),
            1.0,
        )
        if discriminant < -discriminant_tolerance:
            ttc = NO_COLLISION_TTC_SECONDS
        else:
            square_root = math.sqrt(max(0.0, discriminant))
            roots = (
                (-relative_velocity_z - square_root) / relative_acceleration_z,
                (-relative_velocity_z + square_root) / relative_acceleration_z,
            )
            collision_roots = [
                root for root in roots if math.isfinite(root) and root >= 0.0
            ]
            ttc = (
                min(min(collision_roots), NO_COLLISION_TTC_SECONDS)
                if collision_roots
                else NO_COLLISION_TTC_SECONDS
            )

    if ttc <= CRITICAL_TTC_SECONDS:
        hazard_level: HazardLevel = "critical"
    elif ttc <= WARNING_TTC_SECONDS:
        hazard_level = "warning"
    else:
        hazard_level = "safe"

    return CollisionRiskEstimate(ttc=ttc, hazard_level=hazard_level)


def estimate_risk_frames(
    frames: Sequence[Mapping[str, Any]],
    emit_warnings: bool = True,
    acceleration_smoothing: float = DEFAULT_ACCELERATION_SMOOTHING,
    max_abs_acceleration: float = DEFAULT_MAX_ABS_ACCELERATION,
) -> list[dict[str, Any]]:
    """Complete and validate Layer 2 frames with TTC and hazard information."""
    if isinstance(frames, (str, bytes)) or not isinstance(frames, Sequence):
        raise ValueError("frames must be a sequence")

    output_frames: list[dict[str, Any]] = []
    previous_frame_id: int | None = None
    acceleration_estimator = RelativeAccelerationEstimator(
        smoothing_factor=acceleration_smoothing,
        max_abs_acceleration=max_abs_acceleration,
    )

    for raw_frame in frames:
        if not isinstance(raw_frame, Mapping):
            raise ValueError("each frame must be an object")
        metadata = raw_frame.get("frame_metadata")
        if not isinstance(metadata, Mapping):
            raise ValueError("frame_metadata must be an object")
        frame_id = metadata.get("frame_id")
        if isinstance(frame_id, bool) or not isinstance(frame_id, int):
            raise ValueError("frame_id must be an integer")
        if previous_frame_id is not None and frame_id <= previous_frame_id:
            raise ValueError("frames must be ordered by strictly increasing frame_id")
        previous_frame_id = frame_id
        timestamp = _finite_number(metadata.get("timestamp"), "timestamp")

        tracked_objects = raw_frame.get("tracked_objects")
        if (
            isinstance(tracked_objects, (str, bytes))
            or not isinstance(tracked_objects, Sequence)
        ):
            raise ValueError("tracked_objects must be a sequence")

        completed_objects: list[dict[str, Any]] = []
        frame_has_critical_risk = False
        for tracked_object in tracked_objects:
            if not isinstance(tracked_object, Mapping):
                raise ValueError("each tracked object must be an object")
            track_id = tracked_object.get("track_id")
            kinematics = tracked_object.get("kinematics")
            if not isinstance(kinematics, Mapping):
                raise ValueError(f"missing kinematics for track_id={track_id}")
            if "relative_velocity_z" not in kinematics:
                raise ValueError(
                    f"missing relative_velocity_z for track_id={track_id}"
                )

            depth_z = _finite_number(tracked_object.get("depth_z"), "depth_z")
            relative_velocity_z = _finite_number(
                kinematics.get("relative_velocity_z"), "relative_velocity_z"
            )
            relative_acceleration_z = acceleration_estimator.update(
                track_id=track_id,
                velocity_z=relative_velocity_z,
                timestamp=timestamp,
            )
            estimate = estimate_collision_risk(
                depth_z,
                relative_velocity_z,
                relative_acceleration_z,
            )
            kinematics_state = KinematicsState(
                relative_velocity_z=relative_velocity_z,
                relative_acceleration_z=relative_acceleration_z,
                ttc=estimate.ttc,
                lateral_velocity_x=kinematics.get("lateral_velocity_x", 0.0),
                tlc=kinematics.get("tlc", 99.9),
                is_predictive_cut_in=kinematics.get(
                    "is_predictive_cut_in", False
                ),
                is_cut_in=kinematics.get("is_cut_in", False),
                hazard_level=estimate.hazard_level,
            )

            completed_object = {
                "track_id": track_id,
                "class_name": tracked_object.get("class_name"),
                "bbox": tracked_object.get("bbox"),
                "depth_z": depth_z,
                "kinematics": _model_to_dict(kinematics_state),
            }
            completed_objects.append(completed_object)

            if estimate.hazard_level == "critical":
                frame_has_critical_risk = True
            if emit_warnings and estimate.ttc < CRITICAL_TTC_SECONDS:
                print(
                    "COLLISION WARNING: "
                    f"frame_id={frame_id}, track_id={track_id}, "
                    f"depth_z={depth_z:.2f}m, "
                    f"V_rel={relative_velocity_z:.2f}m/s, "
                    f"A_rel={relative_acceleration_z:.2f}m/s^2, "
                    f"TTC={estimate.ttc:.6f}s"
                )

        existing_alerts = raw_frame.get("system_alerts", {})
        if not isinstance(existing_alerts, Mapping):
            raise ValueError("system_alerts must be an object when present")
        layer2_frame = Layer2_KinematicsOutput(
            frame_metadata=dict(metadata),
            scene_understanding=raw_frame.get("scene_understanding"),
            tracked_objects=completed_objects,
            system_alerts={
                "trigger_fcw": frame_has_critical_risk,
                "trigger_ldw": existing_alerts.get("trigger_ldw", False),
            },
            lanes=raw_frame.get("lanes")
        )
        output_frames.append(_model_to_dict(layer2_frame))

    return output_frames


def estimate_risk_json_file(
    input_path: str | Path,
    output_path: str | Path | None = None,
    emit_warnings: bool = True,
    acceleration_smoothing: float = DEFAULT_ACCELERATION_SMOOTHING,
    max_abs_acceleration: float = DEFAULT_MAX_ABS_ACCELERATION,
) -> list[dict[str, Any]]:
    """Read momentum JSON, calculate collision risk, and write valid Layer 2 JSON."""
    source_path = Path(input_path)
    with source_path.open(encoding="utf-8") as source_file:
        frames = json.load(source_file)

    output_frames = estimate_risk_frames(
        frames,
        emit_warnings=emit_warnings,
        acceleration_smoothing=acceleration_smoothing,
        max_abs_acceleration=max_abs_acceleration,
    )
    if output_path is not None:
        destination_path = Path(output_path)
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        with destination_path.open("w", encoding="utf-8") as destination_file:
            json.dump(output_frames, destination_file, ensure_ascii=False, indent=2)
    return output_frames


def _model_to_dict(model: Any) -> dict[str, Any]:
    if hasattr(model, "model_dump"):
        return model.model_dump()
    return model.dict()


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


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Calculate TTC and hazard level for Layer 2 tracked objects"
    )
    parser.add_argument(
        "--input",
        default="data/mock/L2_out_scenario_approaching_car.json",
        help="Momentum-enriched JSON containing depth_z and relative_velocity_z",
    )
    parser.add_argument(
        "--output",
        default="data/mock/L2_out_scenario_approaching_car.json",
        help="Destination for the completed and validated Layer 2 JSON",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Do not print collision warnings to the console",
    )
    parser.add_argument(
        "--acceleration-smoothing",
        type=float,
        default=DEFAULT_ACCELERATION_SMOOTHING,
        help="EMA factor for relative acceleration (0 < value <= 1)",
    )
    parser.add_argument(
        "--max-abs-acceleration",
        type=float,
        default=DEFAULT_MAX_ABS_ACCELERATION,
        help="Clamp acceleration magnitude in m/s^2 to reject spikes",
    )
    args = parser.parse_args()

    output_frames = estimate_risk_json_file(
        input_path=args.input,
        output_path=args.output,
        emit_warnings=not args.quiet,
        acceleration_smoothing=args.acceleration_smoothing,
        max_abs_acceleration=args.max_abs_acceleration,
    )
    critical_frames = sum(
        frame["system_alerts"]["trigger_fcw"] for frame in output_frames
    )
    print(
        f"Estimated collision risk for {len(output_frames)} frames; "
        f"critical frames: {critical_frames}; output: {args.output}"
    )


if __name__ == "__main__":
    main()
