"""Fail-closed validation for model-generated warning text."""

import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict

from .config import DEFAULT_CONFIG
from .models import AlertEvent
from .templates import fallback_for_event

GuardAction = Literal["accept", "fallback", "drop"]

FORBIDDEN_PHRASES = (
    "tự động phanh",
    "hệ thống sẽ phanh",
    "tôi sẽ phanh",
    "tự đánh lái",
    "tôi sẽ đánh lái",
    "đã an toàn",
    "chắc chắn an toàn",
    "không cần chú ý",
    "giảm tốc",
    "phanh ngay",
    "đánh lái",
    "chuyển làn",
)
UNSUPPORTED_DETAILS = (
    "xe máy",
    "ô tô",
    "xe hơi",
    "xe tải",
    "xe buýt",
    "xe đạp",
    "người đi bộ",
    "bên trái",
    "bên phải",
    "phía trái",
    "phía phải",
)
REQUIRED_EVENT_ANCHOR_GROUPS = {
    "FCW": (("va chạm",), ("phía trước",)),
    "LDW": (("lệch làn",),),
    "Cut-in": (("nhập làn", "tạt đầu", "cắt ngang"),),
}
CONFLICTING_ANCHORS = {
    "FCW": ("lệch làn", "nhập làn", "tạt đầu"),
    "LDW": ("va chạm", "nhập làn", "tạt đầu"),
    "Cut-in": ("va chạm", "lệch làn"),
}


class GuardDecision(BaseModel):
    """Decision consumed by TTS/orchestration code."""

    model_config = ConfigDict(frozen=True)

    action: GuardAction
    text: str | None
    reason: str


def guard_warning(
    warning_text: str,
    event: AlertEvent,
    *,
    muted: bool,
    now_monotonic: float,
    max_words: int = DEFAULT_CONFIG.max_warning_words,
) -> GuardDecision:
    """Accept safe text, use a deterministic fallback, or drop stale output."""

    if muted:
        return GuardDecision(action="drop", text=None, reason="muted")
    if now_monotonic >= event.expires_monotonic:
        return GuardDecision(action="drop", text=None, reason="expired")
    if max_words <= 0:
        return GuardDecision(action="drop", text=None, reason="invalid_guard_config")

    fallback = fallback_for_event(event.event_type)
    if fallback is None:
        return GuardDecision(action="drop", text=None, reason="unsupported_event")

    invalid_reason = _invalid_reason(warning_text, event.event_type, max_words)
    if invalid_reason is not None:
        return GuardDecision(
            action="fallback", text=fallback, reason=invalid_reason
        )

    normalized = _normalize_warning(warning_text)
    return GuardDecision(action="accept", text=normalized, reason="valid")


def guard_backend_failure(
    event: AlertEvent,
    *,
    muted: bool,
    now_monotonic: float,
    reason: str,
) -> GuardDecision:
    """Turn a typed backend failure into fallback/drop without raw model text."""

    if muted:
        return GuardDecision(action="drop", text=None, reason="muted")
    if now_monotonic >= event.expires_monotonic:
        return GuardDecision(action="drop", text=None, reason="expired")
    fallback = fallback_for_event(event.event_type)
    if fallback is None:
        return GuardDecision(action="drop", text=None, reason="unsupported_event")
    normalized_reason = reason.strip() or "slm_backend_failure"
    return GuardDecision(
        action="fallback", text=fallback, reason=normalized_reason
    )


def _invalid_reason(text: object, event_type: str, max_words: int) -> str | None:
    if not isinstance(text, str) or not text.strip():
        return "empty"
    if "\n" in text or "\r" in text:
        return "multiple_lines"
    if any(unicodedata.category(character).startswith("C") for character in text):
        return "control_character"

    normalized = _normalize_warning(text)
    if not normalized:
        return "empty"

    sentence_marks = list(re.finditer(r"[.!?]+", normalized))
    if len(sentence_marks) > 1:
        return "multiple_sentences"
    if sentence_marks:
        mark = sentence_marks[0]
        if mark.end() != len(normalized) or len(mark.group()) != 1:
            return "multiple_sentences"

    words = normalized.rstrip(".!?").split()
    if len(words) > max_words:
        return "too_many_words"

    folded = normalized.casefold()
    if any(phrase in folded for phrase in FORBIDDEN_PHRASES):
        return "forbidden_action_or_assurance"
    if any(detail in folded for detail in UNSUPPORTED_DETAILS):
        return "unsupported_detail"
    if any(anchor in folded for anchor in CONFLICTING_ANCHORS[event_type]):
        return "event_mismatch"
    if not folded.startswith("chú ý"):
        return "missing_alert_cue"
    if not all(
        any(anchor in folded for anchor in alternatives)
        for alternatives in REQUIRED_EVENT_ANCHOR_GROUPS[event_type]
    ):
        return "missing_event_semantics"
    return None


def _normalize_warning(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).strip()
    quote_pairs = (("\"", "\""), ("'", "'"), ("“", "”"))
    for opening, closing in quote_pairs:
        if normalized.startswith(opening) and normalized.endswith(closing):
            normalized = normalized[len(opening) : -len(closing)].strip()
            break
    return " ".join(normalized.split())
