import json

import pytest

from edge_agent.src.Layer2.layer2_pipeline import (
    Layer2PipelineConfig,
    run_layer2_frames,
    run_layer2_json_file,
)
from edge_agent.src.contracts import Layer2_KinematicsOutput
from tools.mock_generator.generate_cut_in_data import generate_cut_in_scenario
from tools.mock_generator.generate_data import generate_approaching_car_scenario


def test_pipeline_produces_pydantic_valid_layer2_without_intermediate_files() -> None:
    layer1_frames = generate_approaching_car_scenario(
        num_frames=10,
        start_depth=20.0,
        fps=30,
    )

    output = run_layer2_frames(
        layer1_frames,
        config=Layer2PipelineConfig(emit_collision_warnings=False),
    )
    validated = [Layer2_KinematicsOutput(**frame) for frame in output]

    assert len(validated) == 10
    assert {obj.track_id for frame in validated for obj in frame.tracked_objects} == {1}
    assert validated[0].tracked_objects[0].kinematics.relative_velocity_z == 0.0
    assert validated[1].tracked_objects[0].kinematics.relative_velocity_z < 0.0
    assert all("lanes" not in frame for frame in output)
    assert all("objects" not in frame for frame in output)


def test_pipeline_preserves_predictive_and_actual_cut_in_in_final_contract() -> None:
    output = run_layer2_frames(
        generate_cut_in_scenario(),
        config=Layer2PipelineConfig(emit_collision_warnings=False),
    )

    second_kinematics = output[1]["tracked_objects"][0]["kinematics"]
    crossing_kinematics = output[25]["tracked_objects"][0]["kinematics"]

    assert second_kinematics["tlc"] == pytest.approx(94.0 / 180.0)
    assert second_kinematics["is_predictive_cut_in"] is True
    assert second_kinematics["is_cut_in"] is True
    assert crossing_kinematics["is_predictive_cut_in"] is False
    assert crossing_kinematics["is_cut_in"] is True


def test_json_pipeline_writes_only_requested_final_output(tmp_path) -> None:
    input_path = tmp_path / "L1.json"
    output_path = tmp_path / "result" / "L2.json"
    input_path.write_text(
        json.dumps(generate_cut_in_scenario(num_frames=5)), encoding="utf-8"
    )

    result = run_layer2_json_file(
        input_path,
        output_path,
        config=Layer2PipelineConfig(emit_collision_warnings=False),
    )

    assert json.loads(output_path.read_text(encoding="utf-8")) == result
    assert sorted(path.name for path in tmp_path.rglob("*.json")) == [
        "L1.json",
        "L2.json",
    ]


def test_json_pipeline_rejects_non_array_input(tmp_path) -> None:
    input_path = tmp_path / "invalid.json"
    input_path.write_text(json.dumps({"frame_metadata": {}}), encoding="utf-8")

    with pytest.raises(ValueError, match="list of frames"):
        run_layer2_json_file(input_path, tmp_path / "L2.json")
