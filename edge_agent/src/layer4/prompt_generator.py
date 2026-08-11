"""Deterministic, contract-grounded prompts for Layer 4 warnings."""

from typing import Protocol

from .config import DEFAULT_CONFIG
from .models import AlertEvent

WEATHER_CONTEXT = {
    "rainy": "trời mưa",
    "foggy": "trời có sương mù",
}
LIGHTING_CONTEXT = {
    "night": "ban đêm",
    "twilight": "trời chạng vạng",
}


class TokenCounter(Protocol):
    """Counter abstraction replaced by a real model tokenizer in Phase 2."""

    def count(self, text: str) -> int:
        """Return the number of tokens in ``text``."""


class PromptBudgetExceededError(ValueError):
    """Raised when even the minimal grounded prompt exceeds its token budget."""

    def __init__(self, *, token_count: int, max_tokens: int) -> None:
        super().__init__(
            f"Minimal Layer 4 prompt uses {token_count} tokens; budget is {max_tokens}"
        )
        self.token_count = token_count
        self.max_tokens = max_tokens


def generate_prompt(
    event: AlertEvent,
    token_counter: TokenCounter,
    max_tokens: int = DEFAULT_CONFIG.max_prompt_tokens,
    max_warning_words: int = DEFAULT_CONFIG.max_warning_words,
) -> str:
    """Render the richest grounded prompt that fits the injected token budget."""

    if max_tokens <= 0:
        raise ValueError("max_tokens must be greater than zero")
    if max_warning_words <= 0:
        raise ValueError("max_warning_words must be greater than zero")

    instruction = (
        f"Viết đúng một cảnh báo tiếng Việt, tối đa {max_warning_words} từ; "
        "không thêm dữ kiện."
    )
    base = f"Sự kiện {event.event_type}"
    ttc = f"TTC {event.ttc_closest:.1f} giây"
    optional_context = [
        context
        for context in (
            WEATHER_CONTEXT.get(event.weather),
            LIGHTING_CONTEXT.get(event.lighting),
        )
        if context is not None
    ]

    candidates = [
        _join_prompt([base, ttc, *optional_context], instruction),
        _join_prompt([base, ttc], instruction),
        _join_prompt([base], instruction),
    ]

    seen: set[str] = set()
    last_count = 0
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        last_count = token_counter.count(candidate)
        if last_count <= max_tokens:
            return candidate

    raise PromptBudgetExceededError(token_count=last_count, max_tokens=max_tokens)


def _join_prompt(facts: list[str], instruction: str) -> str:
    return f"{'; '.join(facts)}. {instruction}"
