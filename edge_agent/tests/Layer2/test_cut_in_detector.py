import json

import pytest

from edge_agent.src.Layer2.cut_in_detector import (
    CutInDetector,
    bbox_bottom_center,
    build_ego_lane_polygon,
    detect_cut_in_frames,
    detect_cut_in_json_file,
    point_in_polygon,
)
from edge_agent.src.Layer2.iou_tracker import track_frames
from tools.mock_generator.generate_cut_in_data import generate_cut_in_scenario

LEFT_LANE = [[500.0, 720.0], [550.0, 450.0], [600.0, 200.0]]
RIGHT_LANE = [[780.0, 720.0], [730.0, 450.0], [680.0, 200.0]]


def tracked_frame(frame_id: int, center_x: float, track_id: int = 1) -> dict:
    return {
        "frame_metadata": {"frame_id": frame_id, "timestamp": frame_id / 30},
        "scene_understanding": {"weather": "clear", "lighting": "day"},
        "tracked_objects": [
            {
                "track_id": track_id,
                "class_name": "car",
                "confidence": 0.95,
                "bbox": [center_x - 50.0, 380.0, center_x + 50.0, 450.0],
                "depth_z": 30.0,
            }
        ],
        "lanes": {"left_lane": LEFT_LANE, "right_lane": RIGHT_LANE},
    }


def test_bbox_footprint_uses_bottom_center() -> None:
    assert bbox_bottom_center([10.0, 20.0, 30.0, 50.0]) == (20.0, 50.0)


def test_point_in_polygon_includes_lane_boundary() -> None:
    polygon = build_ego_lane_polygon(LEFT_LANE, RIGHT_LANE)

    assert point_in_polygon((640.0, 450.0), polygon) is True
    assert point_in_polygon((550.0, 450.0), polygon) is True
    assert point_in_polygon((549.9, 450.0), polygon) is False


def test_detector_flags_only_outside_to_inside_transition() -> None:
    detector = CutInDetector()

    outside = detector.update(1, [450.0, 380.0, 550.0, 450.0], LEFT_LANE, RIGHT_LANE)
    crossing = detector.update(1, [500.0, 380.0, 600.0, 450.0], LEFT_LANE, RIGHT_LANE)
    inside = detector.update(1, [510.0, 380.0, 610.0, 450.0], LEFT_LANE, RIGHT_LANE)

    assert outside.is_in_ego_lane is False
    assert outside.is_cut_in is False
    assert crossing.is_cut_in is True
    assert inside.is_cut_in is False


def test_object_born_inside_is_not_a_cut_in() -> None:
    detector = CutInDetector()

    assignment = detector.update(
        1, [590.0, 380.0, 690.0, 450.0], LEFT_LANE, RIGHT_LANE
    )

    assert assignment.is_in_ego_lane is True
    assert assignment.is_cut_in is False


def test_frame_processing_preserves_existing_kinematics_and_input() -> None:
    frames = [tracked_frame(1, 544.0), tracked_frame(2, 550.0)]
    frames[1]["tracked_objects"][0]["kinematics"] = {
        "relative_velocity_z": -5.0
    }

    output = detect_cut_in_frames(frames)

    assert "kinematics" not in frames[0]["tracked_objects"][0]
    assert output[0]["tracked_objects"][0]["kinematics"]["is_cut_in"] is False
    assert output[1]["tracked_objects"][0]["kinematics"] == {
        "relative_velocity_z": -5.0,
        "is_cut_in": True,
    }


def test_mock_cut_in_is_detected_on_exact_footprint_crossing_frame() -> None:
    raw_frames = generate_cut_in_scenario()
    tracked_frames = track_frames(raw_frames)

    output = detect_cut_in_frames(tracked_frames)
    cut_in_frames = [
        frame["frame_metadata"]["frame_id"]
        for frame in output
        if frame["tracked_objects"][0]["kinematics"]["is_cut_in"]
    ]

    assert {frame["tracked_objects"][0]["track_id"] for frame in output} == {1}
    assert cut_in_frames == [26]


def test_json_integration_writes_cut_in_flag(tmp_path) -> None:
    input_path = tmp_path / "tracked.json"
    output_path = tmp_path / "cut_in.json"
    input_path.write_text(
        json.dumps([tracked_frame(1, 544.0), tracked_frame(2, 550.0)]),
        encoding="utf-8",
    )

    result = detect_cut_in_json_file(input_path, output_path)
    written = json.loads(output_path.read_text(encoding="utf-8"))

    assert written == result
    assert written[1]["tracked_objects"][0]["kinematics"]["is_cut_in"] is True


def test_invalid_lane_polygon_is_rejected() -> None:
    with pytest.raises(ValueError):
        build_ego_lane_polygon([[0.0, 0.0]], RIGHT_LANE)
