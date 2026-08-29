"""Tests for fail-closed warning validation and deterministic fallbacks."""

import pytest

from edge_agent.src.layer4.models import AlertEvent
from edge_agent.src.layer4.output_guard import guard_backend_failure, guard_warning
from edge_agent.src.layer4.templates import FALLBACK_WARNINGS


def make_event(event_type="FCW", *, expires=11.5) -> AlertEvent:
    return AlertEvent(
        source_frame_id=77,
        source_timestamp=123.0,
        event_type=event_type,
        ttc_closest=2.0,
        weather="rainy",
        lighting="night",
        created_monotonic=10.0,
        expires_monotonic=expires,
    )


@pytest.mark.parametrize(
    ("event_type", "warning"),
    list(FALLBACK_WARNINGS.items()),
)
def test_valid_warning_is_accepted(event_type, warning) -> None:
    decision = guard_warning(
        warning, make_event(event_type), muted=False, now_monotonic=10.1
    )

    assert decision.action == "accept"
    assert decision.text == warning
    assert decision.reason == "valid"


@pytest.mark.parametrize(
    ("warning", "reason"),
    [
        ("", "empty"),
        ("Chú ý va chạm. Dừng lại.", "multiple_sentences"),
        ("Chú ý va chạm\nphía trước.", "multiple_lines"),
        (
            "Chú ý nguy cơ va chạm rất nghiêm trọng đang xuất hiện ngay phía trước xe.",
            "too_many_words",
        ),
        ("Hệ thống sẽ phanh để tránh va chạm.", "forbidden_action_or_assurance"),
        ("Xe máy bên phải có nguy cơ va chạm.", "unsupported_detail"),
        ("Chú ý xe đang lệch làn.", "event_mismatch"),
        ("Chú ý thời tiết xấu.", "missing_event_semantics"),
        ("Bảo vệ phía trước, trời mưa, ban đêm.", "missing_alert_cue"),
        ("Chú ý nguy cơ phía trước.", "missing_event_semantics"),
        ("Chú ý nguy cơ va chạm.", "missing_event_semantics"),
    ],
)
def test_invalid_warning_uses_event_fallback(warning, reason) -> None:
    event = make_event("FCW")
    decision = guard_warning(
        warning, event, muted=False, now_monotonic=10.1
    )

    assert decision.action == "fallback"
    assert decision.text == FALLBACK_WARNINGS["FCW"]
    assert decision.reason == reason


def test_muted_output_is_dropped_without_fallback() -> None:
    decision = guard_warning(
        "",
        make_event(),
        muted=True,
        now_monotonic=10.1,
    )

    assert decision.action == "drop"
    assert decision.text is None
    assert decision.reason == "muted"


def test_expired_output_is_dropped_without_fallback() -> None:
    decision = guard_warning(
        "",
        make_event(expires=10.5),
        muted=False,
        now_monotonic=10.5,
    )

    assert decision.action == "drop"
    assert decision.text is None
    assert decision.reason == "expired"


def test_unknown_event_is_dropped_defensively() -> None:
    event = make_event().model_copy(update={"event_type": "unknown"})

    decision = guard_warning(
        "Chú ý nguy hiểm.", event, muted=False, now_monotonic=10.1
    )

    assert decision.action == "drop"
    assert decision.reason == "unsupported_event"


def test_whitespace_unicode_and_wrapping_quotes_are_normalized() -> None:
    decision = guard_warning(
        "  “Chú   ý xe đang lệch làn.”  ",
        make_event("LDW"),
        muted=False,
        now_monotonic=10.1,
    )

    assert decision.action == "accept"
    assert decision.text == "Chú ý xe đang lệch làn."


@pytest.mark.parametrize("reason", ["slm_unavailable", "slm_timeout"])
def test_backend_failure_uses_typed_fallback_reason(reason: str) -> None:
    decision = guard_backend_failure(
        make_event(), muted=False, now_monotonic=10.1, reason=reason
    )

    assert decision.action == "fallback"
    assert decision.text == FALLBACK_WARNINGS["FCW"]
    assert decision.reason == reason


def test_backend_failure_is_still_dropped_when_muted_or_expired() -> None:
    muted = guard_backend_failure(
        make_event(), muted=True, now_monotonic=10.1, reason="slm_timeout"
    )
    expired = guard_backend_failure(
        make_event(expires=10.1),
        muted=False,
        now_monotonic=10.1,
        reason="slm_timeout",
    )

    assert muted.action == "drop"
    assert muted.reason == "muted"
    assert expired.action == "drop"
    assert expired.reason == "expired"
