"""Estimate relative depth velocity for tracked objects with a 1D Kalman filter."""

from __future__ import annotations

import argparse
import json
import math
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np


@dataclass(frozen=True, slots=True)
class MomentumEstimate:
    """Depth and velocity estimate for one observation of a track."""

    filtered_depth_z: float
    raw_velocity_z: float
    relative_velocity_z: float
    is_initialized: bool


class KalmanDepthVelocityFilter:
    """Constant-velocity Kalman filter for one track along the camera Z axis.

    The state vector is ``[depth_z, relative_velocity_z]``. Only depth is
    measured; velocity is inferred from successive depth measurements.
    """

    def __init__(
        self,
        initial_depth_z: float,
        initial_timestamp: float,
        measurement_std: float = 0.5,
        acceleration_std: float = 2.0,
        initial_position_variance: float = 1.0,
        initial_velocity_variance: float = 25.0,
    ) -> None:
        initial_depth_z = _finite_number(initial_depth_z, "initial_depth_z")
        initial_timestamp = _finite_number(initial_timestamp, "initial_timestamp")
        measurement_std = _positive_number(measurement_std, "measurement_std")
        acceleration_std = _positive_number(acceleration_std, "acceleration_std")
        initial_position_variance = _positive_number(
            initial_position_variance, "initial_position_variance"
        )
        initial_velocity_variance = _positive_number(
            initial_velocity_variance, "initial_velocity_variance"
        )
        if initial_depth_z < 0.0:
            raise ValueError("initial_depth_z must be non-negative")

        self.state = np.array([initial_depth_z, 0.0], dtype=float)
        self.covariance = np.diag(
            [initial_position_variance, initial_velocity_variance]
        )
        self.measurement_variance = measurement_std**2
        self.acceleration_variance = acceleration_std**2
        self.previous_depth_z = initial_depth_z
        self.previous_timestamp = initial_timestamp
        self.sample_count = 1

    @property
    def current_depth_z(self) -> float:
        return float(self.state[0])

    @property
    def current_velocity_z(self) -> float:
        return float(self.state[1])

    def update(self, depth_z: float, timestamp: float) -> MomentumEstimate:
        """Incorporate one depth measurement and return raw and filtered velocity."""
        depth_z = _finite_number(depth_z, "depth_z")
        timestamp = _finite_number(timestamp, "timestamp")
        if depth_z < 0.0:
            raise ValueError("depth_z must be non-negative")

        delta_t = timestamp - self.previous_timestamp
        if delta_t <= 0.0:
            raise ValueError("timestamp must increase for each track")

        raw_velocity_z = (depth_z - self.previous_depth_z) / delta_t

        # The first derivative is a much better initial velocity than zero and
        # avoids a long warm-up when measurements arrive at video frame rates.
        if self.sample_count == 1:
            self.state[1] = raw_velocity_z

        transition = np.array([[1.0, delta_t], [0.0, 1.0]], dtype=float)
        measurement_model = np.array([[1.0, 0.0]], dtype=float)
        process_noise = self.acceleration_variance * np.array(
            [
                [delta_t**4 / 4.0, delta_t**3 / 2.0],
                [delta_t**3 / 2.0, delta_t**2],
            ],
            dtype=float,
        )

        predicted_state = transition @ self.state
        predicted_covariance = (
            transition @ self.covariance @ transition.T + process_noise
        )

        innovation = depth_z - (measurement_model @ predicted_state).item()
        innovation_variance = (
            measurement_model
            @ predicted_covariance
            @ measurement_model.T
            + self.measurement_variance
        ).item()
        kalman_gain = (
            predicted_covariance @ measurement_model.T / innovation_variance
        )
        self.state = predicted_state + kalman_gain[:, 0] * innovation

        # Joseph form preserves symmetry and positive semi-definiteness better
        # than the simplified (I - KH)P covariance update.
        identity = np.eye(2, dtype=float)
        correction = identity - kalman_gain @ measurement_model
        measurement_noise = np.array([[self.measurement_variance]], dtype=float)
        self.covariance = (
            correction @ predicted_covariance @ correction.T
            + kalman_gain @ measurement_noise @ kalman_gain.T
        )

        self.previous_depth_z = depth_z
        self.previous_timestamp = timestamp
        self.sample_count += 1

        return MomentumEstimate(
            filtered_depth_z=self.current_depth_z,
            raw_velocity_z=float(raw_velocity_z),
            relative_velocity_z=self.current_velocity_z,
            is_initialized=True,
        )


class MomentumCalculator:
    """Keep one independent depth/velocity filter per tracking ID."""

    def __init__(
        self,
        measurement_std: float = 0.5,
        acceleration_std: float = 2.0,
    ) -> None:
        self.measurement_std = _positive_number(measurement_std, "measurement_std")
        self.acceleration_std = _positive_number(acceleration_std, "acceleration_std")
        self.filters: dict[int, KalmanDepthVelocityFilter] = {}

    def reset(self) -> None:
        """Discard state before processing an independent sequence."""
        self.filters.clear()

    def update(
        self, track_id: int, depth_z: float, timestamp: float
    ) -> MomentumEstimate:
        """Update a track, creating its filter on the first observation."""
        track_id = _track_id(track_id)
        depth_z = _finite_number(depth_z, "depth_z")
        timestamp = _finite_number(timestamp, "timestamp")
        if depth_z < 0.0:
            raise ValueError("depth_z must be non-negative")

        depth_filter = self.filters.get(track_id)
        if depth_filter is None:
            self.filters[track_id] = KalmanDepthVelocityFilter(
                initial_depth_z=depth_z,
                initial_timestamp=timestamp,
                measurement_std=self.measurement_std,
                acceleration_std=self.acceleration_std,
            )
            return MomentumEstimate(
                filtered_depth_z=depth_z,
                raw_velocity_z=0.0,
                relative_velocity_z=0.0,
                is_initialized=False,
            )

        return depth_filter.update(depth_z=depth_z, timestamp=timestamp)


def calculate_momentum_frames(
    frames: Sequence[Mapping[str, Any]],
    measurement_std: float = 0.5,
    acceleration_std: float = 2.0,
    include_diagnostics: bool = False,
) -> list[dict[str, Any]]:
    """Add ``kinematics.relative_velocity_z`` to chronologically ordered frames.

    Input frames are not mutated. The first observation of every track receives
    velocity zero because a derivative needs at least two measurements.
    """
    if isinstance(frames, (str, bytes)) or not isinstance(frames, Sequence):
        raise ValueError("frames must be a sequence")

    calculator = MomentumCalculator(
        measurement_std=measurement_std,
        acceleration_std=acceleration_std,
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
            track_id = _track_id(tracked_object.get("track_id"))
            if track_id in seen_track_ids:
                raise ValueError(f"duplicate track_id {track_id} in frame {frame_id}")
            seen_track_ids.add(track_id)

            estimate = calculator.update(
                track_id=track_id,
                depth_z=tracked_object.get("depth_z"),
                timestamp=timestamp,
            )
            existing_kinematics = tracked_object.get("kinematics", {})
            if not isinstance(existing_kinematics, Mapping):
                raise ValueError("kinematics must be an object when present")
            kinematics = dict(existing_kinematics)
            kinematics["relative_velocity_z"] = estimate.relative_velocity_z
            if include_diagnostics:
                kinematics["raw_velocity_z"] = estimate.raw_velocity_z
                kinematics["filtered_depth_z"] = estimate.filtered_depth_z
                kinematics["velocity_initialized"] = estimate.is_initialized
            tracked_object["kinematics"] = kinematics

        output_frames.append(frame)

    return output_frames


def calculate_momentum_json_file(
    input_path: str | Path,
    output_path: str | Path | None = None,
    measurement_std: float = 0.5,
    acceleration_std: float = 2.0,
    include_diagnostics: bool = False,
) -> list[dict[str, Any]]:
    """Read tracked JSON, calculate momentum, and optionally write the result."""
    source_path = Path(input_path)
    with source_path.open(encoding="utf-8") as source_file:
        frames = json.load(source_file)

    output_frames = calculate_momentum_frames(
        frames,
        measurement_std=measurement_std,
        acceleration_std=acceleration_std,
        include_diagnostics=include_diagnostics,
    )
    if output_path is not None:
        destination_path = Path(output_path)
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        with destination_path.open("w", encoding="utf-8") as destination_file:
            json.dump(output_frames, destination_file, ensure_ascii=False, indent=2)
    return output_frames


def plot_velocity_history(
    frames: Sequence[Mapping[str, Any]],
    output_path: str | Path,
) -> Path:
    """Plot raw and Kalman-filtered Z velocity against frame timestamps.

    Raw velocity is reconstructed from successive depth measurements, so the
    JSON does not need diagnostic fields. The first observation of each track
    is omitted because velocity is not initialized until its second sample.
    """
    # Keep plotting optional for library users and force a headless backend for
    # edge devices that do not run a desktop display server.
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    histories: dict[int, list[tuple[float, float, float]]] = {}
    first_timestamp: float | None = None

    for frame in frames:
        metadata = frame.get("frame_metadata")
        if not isinstance(metadata, Mapping):
            raise ValueError("frame_metadata must be an object")
        timestamp = _finite_number(metadata.get("timestamp"), "timestamp")
        if first_timestamp is None:
            first_timestamp = timestamp

        tracked_objects = frame.get("tracked_objects")
        if (
            isinstance(tracked_objects, (str, bytes))
            or not isinstance(tracked_objects, Sequence)
        ):
            raise ValueError("tracked_objects must be a sequence")
        for tracked_object in tracked_objects:
            if not isinstance(tracked_object, Mapping):
                raise ValueError("each tracked object must be an object")
            track_id = _track_id(tracked_object.get("track_id"))
            depth_z = _finite_number(tracked_object.get("depth_z"), "depth_z")
            kinematics = tracked_object.get("kinematics")
            if not isinstance(kinematics, Mapping):
                raise ValueError("kinematics must be an object")
            filtered_velocity = _finite_number(
                kinematics.get("relative_velocity_z"), "relative_velocity_z"
            )
            histories.setdefault(track_id, []).append(
                (timestamp, depth_z, filtered_velocity)
            )

    if not histories or first_timestamp is None:
        raise ValueError("frames contain no tracked objects to plot")

    track_ids = sorted(histories)
    figure, axes = plt.subplots(
        len(track_ids),
        1,
        figsize=(12, max(4.0, 3.5 * len(track_ids))),
        squeeze=False,
        sharex=True,
    )

    for row, track_id in enumerate(track_ids):
        axis = axes[row][0]
        samples = histories[track_id]
        if len(samples) < 2:
            axis.text(
                0.5,
                0.5,
                "Not enough samples to estimate velocity",
                ha="center",
                va="center",
                transform=axis.transAxes,
            )
        else:
            timestamps = np.asarray([sample[0] for sample in samples], dtype=float)
            depths = np.asarray([sample[1] for sample in samples], dtype=float)
            filtered_velocity = np.asarray(
                [sample[2] for sample in samples], dtype=float
            )
            delta_t = np.diff(timestamps)
            if np.any(delta_t <= 0.0):
                raise ValueError(f"timestamp must increase for track_id {track_id}")

            raw_velocity = np.diff(depths) / delta_t
            elapsed_time = timestamps[1:] - first_timestamp
            # Skip the first sample (warm-up zero) from both curves. This avoids
            # presenting initialization as a real jump in object velocity.
            axis.plot(
                elapsed_time,
                raw_velocity,
                color="tab:orange",
                alpha=0.35,
                linewidth=1.0,
                label="Raw derivative",
            )
            axis.plot(
                elapsed_time,
                filtered_velocity[1:],
                color="tab:blue",
                linewidth=2.0,
                label="Kalman velocity",
            )

        axis.axhline(0.0, color="black", linewidth=0.8, alpha=0.5)
        axis.set_title(f"Relative Z velocity - track_id {track_id}")
        axis.set_ylabel("Velocity (m/s)")
        axis.grid(True, alpha=0.25)
        axis.legend(loc="best")

    axes[-1][0].set_xlabel(
        f"Timestamp offset from {first_timestamp:.3f} (seconds)"
    )
    figure.suptitle("Raw vs. Kalman-filtered relative velocity", fontsize=14)
    figure.tight_layout()

    destination_path = Path(output_path)
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(destination_path, dpi=150, bbox_inches="tight")
    plt.close(figure)
    return destination_path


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


def _track_id(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("track_id must be a positive integer")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Estimate relative Z velocity with a per-track 1D Kalman filter"
    )
    parser.add_argument(
        "--input",
        default="data/mock/L1_out_scenario_approaching_car_tracked.json",
        help="Path to the tracked JSON array produced by Object Tracking",
    )
    parser.add_argument(
        "--output",
        default="data/mock/L2_out_scenario_approaching_car.json",
        help="Path for the momentum-enriched JSON",
    )
    parser.add_argument("--measurement-std", type=float, default=0.5)
    parser.add_argument("--acceleration-std", type=float, default=2.0)
    parser.add_argument(
        "--include-diagnostics",
        action="store_true",
        help="Also emit raw velocity, filtered depth, and initialization state",
    )
    parser.add_argument(
        "--plot-output",
        help="Optional path for a PNG chart comparing raw and Kalman velocity",
    )
    args = parser.parse_args()

    output_frames = calculate_momentum_json_file(
        input_path=args.input,
        output_path=args.output,
        measurement_std=args.measurement_std,
        acceleration_std=args.acceleration_std,
        include_diagnostics=args.include_diagnostics,
    )
    track_ids = sorted(
        {
            tracked_object["track_id"]
            for frame in output_frames
            for tracked_object in frame["tracked_objects"]
        }
    )
    print(
        f"Calculated momentum for {len(output_frames)} frames; "
        f"track IDs: {track_ids}; output: {args.output}"
    )
    if args.plot_output:
        chart_path = plot_velocity_history(output_frames, args.plot_output)
        print(f"Velocity chart: {chart_path}")


if __name__ == "__main__":
    main()
