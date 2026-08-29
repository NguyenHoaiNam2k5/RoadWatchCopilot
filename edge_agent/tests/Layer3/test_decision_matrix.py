import pytest
from pydantic import ValidationError
from edge_agent.src.contracts import (
    Layer2_KinematicsOutput,
    FrameMetadata,
    SceneUnderstanding,
    TrackedObject,
    KinematicsState,
    SystemAlertFlags,
    Layer3_DecisionOutput
)
from edge_agent.src.Layer3.decision_matrix import PriorityDecisionMatrix

@pytest.fixture
def base_layer2_output():
    return Layer2_KinematicsOutput(
        frame_metadata=FrameMetadata(frame_id=1, timestamp=100.0),
        scene_understanding=SceneUnderstanding(weather="clear", lighting="day"),
        tracked_objects=[],
        system_alerts=SystemAlertFlags(trigger_fcw=False, trigger_ldw=False)
    )

def create_tracked_object(track_id: int, ttc: float, is_cut_in: bool):
    return TrackedObject(
        track_id=track_id,
        class_name="car",
        bbox=[0.0, 0.0, 100.0, 100.0],
        depth_z=20.0,
        kinematics=KinematicsState(
            relative_velocity_z=-5.0,
            ttc=ttc,
            is_cut_in=is_cut_in,
            hazard_level="safe"
        )
    )

def test_decision_matrix_safe(base_layer2_output):
    base_layer2_output.tracked_objects = [
        create_tracked_object(track_id=1, ttc=10.0, is_cut_in=False)
    ]
    
    matrix = PriorityDecisionMatrix(fcw_ttc_threshold=1.0, warning_ttc_threshold=2.5)
    result = matrix.process(base_layer2_output)
    
    assert isinstance(result, Layer3_DecisionOutput)
    assert result.decision_matrix.active_event == "none"
    assert result.decision_matrix.priority_level == 3
    assert result.decision_matrix.actuation_signals.audio == "none"
    assert result.decision_matrix.actuation_signals.visual == "none"
    assert result.decision_matrix.actuation_signals.mute_slm is False
    assert result.passthrough_context.ttc_closest == 10.0

def test_decision_matrix_warning_ttc(base_layer2_output):
    base_layer2_output.tracked_objects = [
        create_tracked_object(track_id=1, ttc=2.0, is_cut_in=False),
        create_tracked_object(track_id=2, ttc=5.0, is_cut_in=False)
    ]
    
    matrix = PriorityDecisionMatrix(fcw_ttc_threshold=1.0, warning_ttc_threshold=2.5)
    result = matrix.process(base_layer2_output)
    
    assert result.decision_matrix.active_event == "FCW"
    assert result.decision_matrix.priority_level == 2
    assert result.decision_matrix.actuation_signals.audio == "chime"
    assert result.decision_matrix.actuation_signals.visual == "yellow_overlay"
    assert result.decision_matrix.actuation_signals.mute_slm is False
    assert result.passthrough_context.ttc_closest == 2.0

def test_decision_matrix_critical_fcw(base_layer2_output):
    base_layer2_output.tracked_objects = [
        create_tracked_object(track_id=1, ttc=0.8, is_cut_in=False),
        create_tracked_object(track_id=2, ttc=1.5, is_cut_in=False)
    ]
    
    matrix = PriorityDecisionMatrix(fcw_ttc_threshold=1.0, warning_ttc_threshold=2.5)
    result = matrix.process(base_layer2_output)
    
    assert result.decision_matrix.active_event == "FCW"
    assert result.decision_matrix.priority_level == 1
    assert result.decision_matrix.actuation_signals.audio == "urgent_beep"
    assert result.decision_matrix.actuation_signals.visual == "red_overlay"
    assert result.decision_matrix.actuation_signals.mute_slm is True
    assert result.passthrough_context.ttc_closest == 0.8

def test_decision_matrix_cut_in(base_layer2_output):
    base_layer2_output.tracked_objects = [
        create_tracked_object(track_id=1, ttc=5.0, is_cut_in=True)
    ]
    
    matrix = PriorityDecisionMatrix(fcw_ttc_threshold=1.0, warning_ttc_threshold=2.5)
    result = matrix.process(base_layer2_output)
    
    assert result.decision_matrix.active_event == "Cut-in"
    assert result.decision_matrix.priority_level == 2
    assert result.decision_matrix.actuation_signals.audio == "chime"
    assert result.decision_matrix.actuation_signals.visual == "yellow_overlay"
    assert result.decision_matrix.actuation_signals.mute_slm is False
    assert result.passthrough_context.ttc_closest == 5.0
