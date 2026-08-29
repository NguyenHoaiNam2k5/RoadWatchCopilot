"""Tests for frame-to-event state transitions."""

from edge_agent.src.layer4.event_gate import EventGate, GateState


def test_full_mock_has_expected_frame_groups_and_transitions(mock_frames) -> None:
    gate = EventGate(monotonic=lambda: 10.0)
    results = [gate.observe(frame) for frame in mock_frames]

    priorities = [frame.decision_matrix.priority_level for frame in mock_frames]
    assert priorities.count(3) == 76
    assert priorities.count(2) == 45
    assert priorities.count(1) == 29
    assert sum(result.alert is not None for result in results) == 1
    assert sum(result.critical_transition for result in results) == 1
    assert sum(result.should_mute for result in results) == 29
    assert sum(result.should_play_urgent for result in results) == 29

    alert = next(result.alert for result in results if result.alert is not None)
    assert alert.source_frame_id == 77
    assert alert.event_type == "FCW"
    assert alert.created_monotonic == 10.0
    assert alert.expires_monotonic == 11.5


def test_repeated_p2_emits_only_one_alert(make_frame) -> None:
    gate = EventGate()
    results = [
        gate.observe(make_frame(index, event="LDW", priority=2))
        for index in range(1, 5)
    ]

    assert [result.alert is not None for result in results] == [True, False, False, False]
    assert results[-1].ignored_reason == "duplicate_p2_episode"


def test_p2_to_p1_mutes_and_does_not_resume_same_episode(make_frame) -> None:
    gate = EventGate()

    first = gate.observe(make_frame(1, event="FCW", priority=2))
    critical = gate.observe(
        make_frame(2, event="FCW", priority=1, mute=True, audio="urgent_beep")
    )
    suppressed = gate.observe(make_frame(3, event="FCW", priority=2))

    assert first.alert is not None
    assert critical.alert is None
    assert critical.should_mute is True
    assert critical.should_play_urgent is True
    assert critical.critical_transition is True
    assert suppressed.alert is None
    assert suppressed.should_mute is False
    assert suppressed.ignored_reason == "episode_suppressed_after_critical"
    assert gate.state is GateState.P1_MUTED


def test_none_closes_episode_and_allows_new_alert(make_frame) -> None:
    gate = EventGate()

    assert gate.observe(make_frame(1, event="FCW", priority=2)).alert is not None
    closed = gate.observe(make_frame(2))
    restarted = gate.observe(make_frame(3, event="FCW", priority=2))

    assert closed.episode_closed is True
    assert gate.state is GateState.P2_ACTIVE
    assert restarted.alert is not None


def test_event_type_change_without_none_replaces_episode(make_frame) -> None:
    gate = EventGate()

    first = gate.observe(make_frame(1, event="FCW", priority=2))
    changed = gate.observe(make_frame(2, event="Cut-in", priority=2))

    assert first.alert is not None
    assert changed.alert is not None
    assert changed.alert.event_type == "Cut-in"
    assert changed.episode_closed is True


def test_different_event_after_critical_can_start_new_episode(make_frame) -> None:
    gate = EventGate()
    gate.observe(make_frame(1, event="FCW", priority=2))
    gate.observe(make_frame(2, event="FCW", priority=1, mute=True))

    changed = gate.observe(make_frame(3, event="LDW", priority=2))

    assert changed.alert is not None
    assert changed.alert.event_type == "LDW"
    assert changed.episode_closed is True


def test_duplicate_and_out_of_order_frames_are_ignored(make_frame) -> None:
    gate = EventGate()

    first = gate.observe(make_frame(2, event="FCW", priority=2))
    duplicate = gate.observe(make_frame(2, event="LDW", priority=2))
    older = gate.observe(make_frame(1, event="Cut-in", priority=2))

    assert first.alert is not None
    assert duplicate.alert is None
    assert older.alert is None
    assert duplicate.ignored_reason == "duplicate_or_out_of_order_frame"
    assert older.ignored_reason == "duplicate_or_out_of_order_frame"
    assert gate.episode_event == "FCW"


def test_priority_three_event_is_not_speech_eligible(make_frame) -> None:
    result = EventGate().observe(make_frame(1, event="FCW", priority=3))

    assert result.alert is None
    assert result.ignored_reason == "event_not_speech_eligible"


def test_mute_signal_interrupts_even_when_priority_is_two(make_frame) -> None:
    result = EventGate().observe(
        make_frame(1, event="LDW", priority=2, mute=True, audio="urgent_beep")
    )

    assert result.alert is None
    assert result.should_mute is True
    assert result.should_play_urgent is True
    assert result.critical_transition is True
