import math

import pytest

from edge_agent.src.contracts import AssociatedObject
from edge_agent.src.iou_tracker import IoUTracker, calculate_iou, track_frames, validate_bbox
from tools.mock_generator.generate_data import generate_approaching_car_scenario


def detection(class_name: str, bbox: list[float], confidence: float = 0.9) -> dict:
    return {
        "class_name": class_name,
        "confidence": confidence,
        "bbox": bbox,
        "depth_z": 20.0,
    }


@pytest.mark.parametrize(
    "bbox",
    [
        [0, 0, 10],
        [0, 0, 0, 10],
        [0, 0, 10, 0],
        [0, 0, math.inf, 10],
        [0, 0, "right", 10],
    ],
)
def test_validate_bbox_rejects_invalid_boxes(bbox: list[object]) -> None:
    with pytest.raises(ValueError):
        validate_bbox(bbox)


def test_calculate_iou_for_identical_disjoint_and_partial_boxes() -> None:
    assert calculate_iou([0, 0, 10, 10], [0, 0, 10, 10]) == pytest.approx(1.0)
    assert calculate_iou([0, 0, 10, 10], [20, 20, 30, 30]) == pytest.approx(0.0)
    assert calculate_iou([0, 0, 10, 10], [5, 0, 15, 10]) == pytest.approx(1 / 3)


def test_iou_threshold_is_strictly_greater_than_half() -> None:
    tracker = IoUTracker(iou_threshold=0.5)
    first = tracker.update([detection("car", [0, 0, 2, 2])])
    second = tracker.update([detection("car", [0, 0, 1, 2])])

    assert first[0].track_id == 1
    assert second[0].track_id == 2


def test_matching_is_class_aware() -> None:
    tracker = IoUTracker()
    tracker.update([detection("car", [0, 0, 10, 10])])

    tracked_objects = tracker.update([detection("person", [0, 0, 10, 10])])

    assert isinstance(tracked_objects[0], AssociatedObject)
    assert tracked_objects[0].track_id == 2


def test_greedy_matching_is_one_to_one_and_allocates_unmatched_id() -> None:
    tracker = IoUTracker()
    tracker.update([detection("car", [0, 0, 10, 10])])

    tracked_objects = tracker.update(
        [
            detection("car", [0, 0, 10, 10]),
            detection("car", [0.5, 0, 10.5, 10]),
        ]
    )

    assert [tracked_object.track_id for tracked_object in tracked_objects] == [1, 2]


def test_approaching_car_keeps_track_id_one_for_all_150_frames() -> None:
    frames = generate_approaching_car_scenario(num_frames=150, start_depth=60.0, fps=30)

    tracked_frames = track_frames(frames)

    assert len(tracked_frames) == 150
    assert all("objects" not in frame for frame in tracked_frames)
    assert all(len(frame["tracked_objects"]) == 1 for frame in tracked_frames)
    assert {frame["tracked_objects"][0]["track_id"] for frame in tracked_frames} == {1}
