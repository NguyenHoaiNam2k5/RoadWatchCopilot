import math

import pytest

from edge_agent.src.contracts import AssociatedObject
from edge_agent.src.Layer2.iou_tracker import (
    IoUTracker,
    TrackState,
    calculate_iou,
    hungarian_assignment,
    track_frames,
    validate_bbox,
)
from tools.mock_generator.generate_data import generate_approaching_car_scenario

MOT_LOW_CONFIDENCE_FRAMES = tuple(range(56, 63))
MOT_PRIMARY_MISSING_INTERVALS = ((101, 110), (131, 160), (181, 211))


def bbox_from_center(center_x: float, width: float = 100.0) -> list[float]:
    return [center_x - width / 2, 265.0, center_x + width / 2, 335.0]


def generate_multi_object_tracking_scenario() -> list[dict]:
    """Self-contained tracker fixture with crossing, low confidence, and occlusion."""
    missing_frames = {
        frame_id
        for start_frame, end_frame in MOT_PRIMARY_MISSING_INTERVALS
        for frame_id in range(start_frame, end_frame + 1)
    }
    low_confidences = (0.62, 0.42, 0.22, 0.12, 0.24, 0.45, 0.68)
    frames = []
    for frame_id in range(1, 241):
        objects = []
        if frame_id <= 229 and frame_id not in missing_frames:
            objects.append(
                detection("car", bbox_from_center(300.0 + 4.0 * (frame_id - 1)))
            )
        if 21 <= frame_id <= 99:
            confidence = 0.93
            if frame_id in MOT_LOW_CONFIDENCE_FRAMES:
                confidence = low_confidences[frame_id - MOT_LOW_CONFIDENCE_FRAMES[0]]
            objects.append(
                detection(
                    "car",
                    bbox_from_center(1240.0 - 15.5 * (frame_id - 21), width=106.0),
                    confidence,
                )
            )
        if frame_id % 2 == 0:
            objects.reverse()
        frames.append(
            {
                "frame_metadata": {"frame_id": frame_id, "timestamp": frame_id / 30},
                "scene_understanding": {"weather": "rainy", "lighting": "night"},
                "objects": objects,
                "lanes": {"left_lane": [], "right_lane": []},
            }
        )
    return frames


def detection(class_name: str, bbox: list[float], confidence: float = 0.9) -> dict:
    return {
        "class_name": class_name,
        "confidence": confidence,
        "bbox": bbox,
        "depth_z": 20.0,
    }


def generate_three_frame_occlusion_scenario() -> list[dict]:
    """Remove the car detection at frames 50-52 and restore it at frame 53."""
    frames = []
    for frame_id in range(1, 54):
        objects = []
        if frame_id not in {50, 51, 52}:
            center_x = 300.0 + 2.0 * (frame_id - 1)
            objects.append(detection("car", bbox_from_center(center_x)))
        frames.append(
            {
                "frame_metadata": {"frame_id": frame_id, "timestamp": frame_id / 30},
                "scene_understanding": {"weather": "clear", "lighting": "day"},
                "objects": objects,
                "lanes": {"left_lane": [], "right_lane": []},
            }
        )
    return frames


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


def test_matching_is_one_to_one_and_allocates_unmatched_id() -> None:
    tracker = IoUTracker()
    tracker.update([detection("car", [0, 0, 10, 10])])

    tracked_objects = tracker.update(
        [
            detection("car", [0, 0, 10, 10]),
            detection("car", [0.5, 0, 10.5, 10]),
        ]
    )

    assert [tracked_object.track_id for tracked_object in tracked_objects] == [1, 2]


def test_hungarian_assignment_avoids_greedy_local_optimum() -> None:
    matrix = [[0.90, 0.80], [0.85, 0.10]]

    matches = hungarian_assignment(matrix, iou_threshold=0.5)

    assert set(matches) == {(0, 1), (1, 0)}


def test_low_confidence_detection_can_continue_but_not_create_track() -> None:
    tracker = IoUTracker(high_confidence_threshold=0.6, low_confidence_threshold=0.1)
    first = tracker.update([detection("car", [0, 0, 10, 10], confidence=0.9)])
    continued = tracker.update([detection("car", [0, 0, 10, 10], confidence=0.2)])

    new_tracker = IoUTracker(high_confidence_threshold=0.6, low_confidence_threshold=0.1)
    rejected_new_track = new_tracker.update(
        [detection("car", [0, 0, 10, 10], confidence=0.2)]
    )

    assert first[0].track_id == 1
    assert continued[0].track_id == 1
    assert rejected_new_track == []
    assert new_tracker.next_track_id == 1


def test_approaching_car_keeps_track_id_one_for_all_150_frames() -> None:
    frames = generate_approaching_car_scenario(num_frames=150, start_depth=60.0, fps=30)

    tracked_frames = track_frames(frames)

    assert len(tracked_frames) == 150
    assert all("objects" not in frame for frame in tracked_frames)
    assert all(len(frame["tracked_objects"]) == 1 for frame in tracked_frames)
    assert {frame["tracked_objects"][0]["track_id"] for frame in tracked_frames} == {1}


def test_multi_object_tracking_keeps_identity_through_crossing_and_low_confidence() -> None:
    frames = generate_multi_object_tracking_scenario()

    tracked_frames = track_frames(frames)

    for frame_id in range(21, 100):
        expected_center = 1240.0 - 15.5 * (frame_id - 21)
        secondary = min(
            tracked_frames[frame_id - 1]["tracked_objects"],
            key=lambda obj: abs((obj["bbox"][0] + obj["bbox"][2]) / 2 - expected_center),
        )
        assert secondary["track_id"] == 2

    for frame_id in MOT_LOW_CONFIDENCE_FRAMES:
        assert len(tracked_frames[frame_id - 1]["tracked_objects"]) == 2


def test_kalman_and_max_age_restore_after_30_frames_but_not_31() -> None:
    frames = generate_multi_object_tracking_scenario()

    tracked_frames = track_frames(frames, max_age=30)

    ten_frame_gap_end = MOT_PRIMARY_MISSING_INTERVALS[0][1]
    thirty_frame_gap_end = MOT_PRIMARY_MISSING_INTERVALS[1][1]
    thirty_one_frame_gap_end = MOT_PRIMARY_MISSING_INTERVALS[2][1]
    assert tracked_frames[ten_frame_gap_end]["tracked_objects"][0]["track_id"] == 1
    assert tracked_frames[thirty_frame_gap_end]["tracked_objects"][0]["track_id"] == 1
    assert tracked_frames[thirty_one_frame_gap_end]["tracked_objects"][0]["track_id"] == 3


def test_track_lifecycle_is_lost_then_removed_on_frame_31() -> None:
    tracker = IoUTracker(max_age=30)
    tracker.update([detection("car", [0, 0, 10, 10])])
    track = tracker.active_tracks[0]

    for missed_frame in range(1, 31):
        tracker.update([])
        assert track.missed_frames == missed_frame
        assert track.state is TrackState.LOST
        assert track in tracker.active_tracks

    tracker.update([])

    assert track.missed_frames == 31
    assert track.state is TrackState.REMOVED
    assert track not in tracker.active_tracks


def test_lost_track_bbox_is_predicted_and_reactivated_with_same_id() -> None:
    tracker = IoUTracker(max_age=30)
    tracker.update([detection("car", [0, 0, 10, 10])])
    tracker.update([detection("car", [3, 0, 13, 10])])
    track = tracker.active_tracks[0]
    center_before_loss = (track.bbox[0] + track.bbox[2]) / 2

    tracker.update([])
    predicted_center = (track.bbox[0] + track.bbox[2]) / 2
    restored = tracker.update([detection("car", [9, 0, 19, 10])])

    assert track.state is TrackState.ACTIVE
    assert track.missed_frames == 0
    assert predicted_center > center_before_loss
    assert restored[0].track_id == 1


def test_acceptance_occlusion_frames_50_to_52_restores_same_id_at_frame_53() -> None:
    frames = generate_three_frame_occlusion_scenario()
    tracker = IoUTracker(max_age=30)
    track = None
    original_track_id = None
    outputs = []

    for frame in frames:
        frame_id = frame["frame_metadata"]["frame_id"]
        tracked_objects = tracker.update(frame["objects"])
        outputs.append(tracked_objects)

        if frame_id == 49:
            track = tracker.active_tracks[0]
            original_track_id = tracked_objects[0].track_id
        elif frame_id == 50:
            assert track is not None
            assert track.state is TrackState.LOST
            assert track.missed_frames == 1
            assert track in tracker.active_tracks
        elif frame_id == 52:
            assert track is not None
            assert track.state is TrackState.LOST
            assert track.missed_frames == 3
            assert track in tracker.active_tracks
        elif frame_id == 53:
            assert track is not None
            assert track.state is TrackState.ACTIVE
            assert track.missed_frames == 0

    assert outputs[49:52] == [[], [], []]
    assert outputs[52][0].track_id == original_track_id
    assert tracker.next_track_id == 2
