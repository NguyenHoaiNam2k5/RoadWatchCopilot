import json
import math

import pytest
from pydantic import ValidationError

from edge_agent.src.Layer2.collision_risk_estimator import (
    NO_COLLISION_TTC_SECONDS,
    RelativeAccelerationEstimator,
    estimate_collision_risk,
    estimate_risk_frames,
    estimate_risk_json_file,
)
from edge_agent.src.contracts import Layer2_KinematicsOutput


def momentum_frame(
    frame_id: int,
    depth_z: float,
    relative_velocity_z: float,
) -> dict:
    return {
        "frame_metadata": {"frame_id": frame_id, "timestamp": frame_id / 30},
        "scene_understanding": {"weather": "clear", "lighting": "day"},
        "tracked_objects": [
            {
                "track_id": 1,
                "class_name": "car",
                "confidence": 0.9,
                "bbox": [0.0, 0.0, 10.0, 10.0],
                "depth_z": depth_z,
                "kinematics": {"relative_velocity_z": relative_velocity_z},
            }
        ],
        "lanes": {"left_lane": [], "right_lane": []},
    }


@pytest.mark.parametrize(
    ("depth_z", "velocity", "expected_ttc", "expected_hazard"),
    [
        (10.0, -20.0, 0.5, "critical"),
        (10.0, -10.0, 1.0, "critical"),
        (20.0, -10.0, 2.0, "warning"),
        (25.0, -10.0, 2.5, "warning"),
        (60.0, -10.0, 6.0, "safe"),
        (10.0, 0.0, 99.9, "safe"),
        (10.0, 5.0, 99.9, "safe"),
    ],
)
def test_ttc_and_hazard_boundaries(
    depth_z: float,
    velocity: float,
    expected_ttc: float,
    expected_hazard: str,
) -> None:
    estimate = estimate_collision_risk(depth_z, velocity)

    assert estimate.ttc == pytest.approx(expected_ttc)
    assert estimate.hazard_level == expected_hazard


@pytest.mark.parametrize(
    ("depth_z", "velocity", "acceleration", "expected_ttc", "expected_hazard"),
    [
        (20.0, -5.0, -5.0, 2.0, "warning"),
        (10.0, -5.0, 2.0, 99.9, "safe"),
        (5.0, -5.0, 1.0, 5.0 - math.sqrt(15.0), "warning"),
        (10.0, 0.0, -2.0, math.sqrt(10.0), "safe"),
    ],
)
def test_kinematic_ttc_uses_smallest_physical_quadratic_root(
    depth_z: float,
    velocity: float,
    acceleration: float,
    expected_ttc: float,
    expected_hazard: str,
) -> None:
    estimate = estimate_collision_risk(depth_z, velocity, acceleration)

    assert estimate.ttc == pytest.approx(expected_ttc)
    assert estimate.hazard_level == expected_hazard


def test_acceleration_estimator_ignores_warmup_then_smooths_and_clamps() -> None:
    estimator = RelativeAccelerationEstimator(
        smoothing_factor=0.2,
        max_abs_acceleration=10.0,
    )

    first = estimator.update(1, 0.0, 0.0)
    second = estimator.update(1, -5.0, 1.0)
    third = estimator.update(1, -6.0, 2.0)
    fourth = estimator.update(1, -30.0, 3.0)

    assert first == 0.0
    assert second == 0.0
    assert third == pytest.approx(-1.0)
    assert fourth == pytest.approx(-2.8)


@pytest.mark.parametrize(
    ("depth_z", "velocity"),
    [(-1.0, -1.0), (math.nan, -1.0), (10.0, math.inf)],
)
def test_invalid_physical_inputs_are_rejected(
    depth_z: float, velocity: float
) -> None:
    with pytest.raises(ValueError):
        estimate_collision_risk(depth_z, velocity)


def test_console_warning_is_strictly_below_one_second(capsys) -> None:
    frames = [
        momentum_frame(1, 10.0, -10.0),
        momentum_frame(2, 9.0, -18.0),
    ]

    result = estimate_risk_frames(frames)
    console = capsys.readouterr().out

    assert "frame_id=1" not in console
    assert "frame_id=2" in console
    assert result[0]["tracked_objects"][0]["kinematics"]["ttc"] == 1.0
    assert result[1]["tracked_objects"][0]["kinematics"]["ttc"] == 0.5


def test_frames_map_to_layer2_pydantic_contract() -> None:
    output = estimate_risk_frames(
        [momentum_frame(1, 60.0, 0.0), momentum_frame(2, 59.67, -10.0)],
        emit_warnings=False,
    )

    validated = [Layer2_KinematicsOutput(**frame) for frame in output]

    assert validated[0].tracked_objects[0].kinematics.ttc == 99.9
    assert validated[0].tracked_objects[0].kinematics.hazard_level == "safe"
    assert validated[1].tracked_objects[0].kinematics.hazard_level == "safe"
    assert validated[1].tracked_objects[0].kinematics.is_cut_in is False
    assert validated[1].tracked_objects[0].kinematics.relative_acceleration_z == 0.0
    assert all(frame.system_alerts.trigger_fcw is False for frame in validated)


def test_critical_risk_sets_fcw_and_preserves_ldw() -> None:
    frame = momentum_frame(1, 5.0, -10.0)
    frame["system_alerts"] = {"trigger_fcw": False, "trigger_ldw": True}

    output = estimate_risk_frames([frame], emit_warnings=False)

    assert output[0]["system_alerts"] == {
        "trigger_fcw": True,
        "trigger_ldw": True,
    }


def test_missing_relative_velocity_is_rejected() -> None:
    frame = momentum_frame(1, 10.0, -5.0)
    frame["tracked_objects"][0]["kinematics"] = {}

    with pytest.raises(ValueError, match="missing relative_velocity_z"):
        estimate_risk_frames([frame])


def test_pydantic_contract_rejects_unknown_hazard_level() -> None:
    frame = estimate_risk_frames(
        [momentum_frame(1, 10.0, -5.0)], emit_warnings=False
    )[0]
    frame["tracked_objects"][0]["kinematics"]["hazard_level"] = "danger"

    with pytest.raises(ValidationError):
        Layer2_KinematicsOutput(**frame)


def test_json_integration_can_complete_layer2_file_in_place(tmp_path) -> None:
    layer2_path = tmp_path / "L2.json"
    layer2_path.write_text(
        json.dumps([momentum_frame(1, 10.0, -20.0)]), encoding="utf-8"
    )

    result = estimate_risk_json_file(
        input_path=layer2_path,
        output_path=layer2_path,
        emit_warnings=False,
    )
    written = json.loads(layer2_path.read_text(encoding="utf-8"))

    assert written == result
    assert written[0]["tracked_objects"][0]["kinematics"] == {
        "relative_velocity_z": -20.0,
        "relative_acceleration_z": 0.0,
        "ttc": 0.5,
        "lateral_velocity_x": 0.0,
        "tlc": 99.9,
        "is_predictive_cut_in": False,
        "is_cut_in": False,
        "hazard_level": "critical",
    }


def test_frame_pipeline_estimates_acceleration_after_two_observations() -> None:
    output = estimate_risk_frames(
        [
            momentum_frame(1, 20.0, 0.0),
            momentum_frame(2, 19.8, -5.0),
            momentum_frame(3, 19.6, -5.1),
        ],
        emit_warnings=False,
    )

    accelerations = [
        frame["tracked_objects"][0]["kinematics"]["relative_acceleration_z"]
        for frame in output
    ]
    assert accelerations[:2] == [0.0, 0.0]
    assert accelerations[2] == pytest.approx(-3.0)
