"""Single source of deterministic Layer 4 fallback warnings."""

from .models import WarningEventType

FALLBACK_WARNINGS: dict[WarningEventType, str] = {
    "FCW": "Chú ý nguy cơ va chạm phía trước.",
    "LDW": "Chú ý xe đang lệch làn.",
    "Cut-in": "Chú ý phương tiện đang nhập làn.",
}


def fallback_for_event(event_type: str) -> str | None:
    """Return the approved warning for an event, if the event is supported."""

    return FALLBACK_WARNINGS.get(event_type)  # type: ignore[arg-type]
