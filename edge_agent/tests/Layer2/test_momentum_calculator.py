import json

import numpy as np
import pytest

from edge_agent.src.Layer2.momentum_calculator import (
    KalmanDepthVelocityFilter,
    MomentumCalculator,
    calculate_momentum_frames,
    calculate_momentum_json_file,
    plot_velocity_history,
)


def tracked_frame(
    frame_id: int,
    timestamp: float,
    objects: list[tuple[int, float]],
) -> dict:
    return {
        "frame_metadata": {"frame_id": frame_id, "timestamp": timestamp},
        "scene_understanding": {"weather": "clear", "lighting": "day"},
        "tracked_objects": [
            {
                "track_id": track_id,
                "class_name": "car",
                "confidence": 0.9,
                "bbox": [0.0, 0.0, 10.0, 10.0],
                "depth_z": depth_z,
            }
            for track_id, depth_z in objects
        ],
        "lanes": {"left_lane": [], "right_lane": []},
    }


def test_first_derivative_has_expected_sign_and_value() -> None:
    calculator = MomentumCalculator()

    first = calculator.update(track_id=1, depth_z=60.0, timestamp=10.0)
    second = calculator.update(track_id=1, depth_z=59.83, timestamp=10.0 + 1 / 30)

    assert first.is_initialized is False
    assert first.relative_velocity_z == 0.0
    assert second.raw_velocity_z == pytest.approx(-5.1)
    assert second.relative_velocity_z == pytest.approx(-5.1)
    assert second.is_initialized is True


def test_positive_velocity_means_object_is_moving_away() -> None:
    calculator = MomentumCalculator()
    calculator.update(track_id=1, depth_z=10.0, timestamp=0.0)

    estimate = calculator.update(track_id=1, depth_z=10.2, timestamp=0.1)

    assert estimate.raw_velocity_z == pytest.approx(2.0)
    assert estimate.relative_velocity_z == pytest.approx(2.0)


def test_each_track_has_independent_filter_state() -> None:
    calculator = MomentumCalculator()
    calculator.update(track_id=1, depth_z=20.0, timestamp=0.0)
    calculator.update(track_id=2, depth_z=40.0, timestamp=0.0)

    approaching = calculator.update(track_id=1, depth_z=19.5, timestamp=0.1)
    receding = calculator.update(track_id=2, depth_z=40.2, timestamp=0.1)

    assert approaching.relative_velocity_z == pytest.approx(-5.0)
    assert receding.relative_velocity_z == pytest.approx(2.0)
    assert set(calculator.filters) == {1, 2}


def test_kalman_velocity_is_smoother_than_raw_derivative_for_noisy_depth() -> None:
    rng = np.random.default_rng(162)
    fps = 30.0
    true_velocity = -5.0
    calculator = MomentumCalculator(measurement_std=0.5, acceleration_std=1.0)
    raw_velocities = []
    filtered_velocities = []

    for frame_index in range(180):
        timestamp = frame_index / fps
        true_depth = 60.0 + true_velocity * timestamp
        noisy_depth = true_depth + float(rng.normal(0.0, 0.5))
        estimate = calculator.update(1, noisy_depth, timestamp)
        if frame_index >= 30:  # Ignore initialization while comparing steady state.
            raw_velocities.append(estimate.raw_velocity_z)
            filtered_velocities.append(estimate.relative_velocity_z)

    raw_rmse = float(
        np.sqrt(np.mean((np.asarray(raw_velocities) - true_velocity) ** 2))
    )
    filtered_rmse = float(
        np.sqrt(np.mean((np.asarray(filtered_velocities) - true_velocity) ** 2))
    )

    assert filtered_rmse < raw_rmse * 0.2
    assert filtered_rmse < 1.0


def test_irregular_timestamps_are_used_instead_of_fixed_fps() -> None:
    calculator = MomentumCalculator()
    calculator.update(track_id=1, depth_z=30.0, timestamp=1.0)
    calculator.update(track_id=1, depth_z=29.8, timestamp=1.1)

    estimate = calculator.update(track_id=1, depth_z=29.2, timestamp=1.4)

    assert estimate.raw_velocity_z == pytest.approx(-2.0)
    assert estimate.relative_velocity_z == pytest.approx(-2.0)


@pytest.mark.parametrize("next_timestamp", [1.0, 0.9])
def test_filter_rejects_non_increasing_timestamp(next_timestamp: float) -> None:
    depth_filter = KalmanDepthVelocityFilter(20.0, 1.0)

    with pytest.raises(ValueError, match="timestamp must increase"):
        depth_filter.update(19.9, next_timestamp)


def test_calculate_frames_preserves_input_and_existing_kinematics() -> None:
    frames = [
        tracked_frame(1, 0.0, [(1, 20.0)]),
        tracked_frame(2, 0.1, [(1, 19.5)]),
    ]
    frames[1]["tracked_objects"][0]["kinematics"] = {"ttc": 3.9}

    result = calculate_momentum_frames(frames, include_diagnostics=True)

    assert "kinematics" not in frames[0]["tracked_objects"][0]
    assert result[0]["tracked_objects"][0]["kinematics"] == {
        "relative_velocity_z": 0.0,
        "raw_velocity_z": 0.0,
        "filtered_depth_z": 20.0,
        "velocity_initialized": False,
    }
    second_kinematics = result[1]["tracked_objects"][0]["kinematics"]
    assert second_kinematics["ttc"] == 3.9
    assert second_kinematics["relative_velocity_z"] == pytest.approx(-5.0)
    assert second_kinematics["velocity_initialized"] is True


def test_calculate_frames_rejects_duplicate_track_id_in_one_frame() -> None:
    frames = [tracked_frame(1, 0.0, [(1, 20.0), (1, 30.0)])]

    with pytest.raises(ValueError, match="duplicate track_id 1"):
        calculate_momentum_frames(frames)


def test_json_file_integration_writes_relative_velocity(tmp_path) -> None:
    input_path = tmp_path / "tracked.json"
    output_path = tmp_path / "momentum.json"
    input_path.write_text(
        json.dumps(
            [
                tracked_frame(1, 10.0, [(7, 15.0)]),
                tracked_frame(2, 10.2, [(7, 14.4)]),
            ]
        ),
        encoding="utf-8",
    )

    result = calculate_momentum_json_file(input_path, output_path)
    written = json.loads(output_path.read_text(encoding="utf-8"))

    assert result[1]["tracked_objects"][0]["kinematics"][
        "relative_velocity_z"
    ] == pytest.approx(-3.0)
    assert written == result


def test_plot_velocity_history_writes_nonempty_png(tmp_path) -> None:
    frames = calculate_momentum_frames(
        [
            tracked_frame(1, 10.0, [(1, 20.0)]),
            tracked_frame(2, 10.1, [(1, 19.5)]),
            tracked_frame(3, 10.2, [(1, 19.0)]),
        ]
    )
    chart_path = tmp_path / "charts" / "velocity.png"

    result_path = plot_velocity_history(frames, chart_path)

    assert result_path == chart_path
    assert chart_path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert chart_path.stat().st_size > 1_000
