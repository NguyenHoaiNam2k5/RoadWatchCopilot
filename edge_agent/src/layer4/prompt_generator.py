"""Deterministic, contract-grounded prompts for Layer 4 warnings."""

from typing import Protocol

from .config import DEFAULT_CONFIG
from .models import AlertEvent

EVENT_SEMANTICS = {
    "FCW": "nguy cơ va chạm phía trước",
    "LDW": "xe đang lệch làn",
    "Cut-in": "phương tiện đang nhập làn",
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

    prompt = (
        f"Ý bắt buộc: {EVENT_SEMANTICS[event.event_type]}. "
        f'Chỉ trả cảnh báo tiếng Việt bắt đầu bằng "Chú ý", tối đa '
        f"{max_warning_words} từ; không ra lệnh, giải thích hoặc thêm dữ kiện."
    )
    token_count = token_counter.count(prompt)
    if token_count <= max_tokens:
        return prompt
    raise PromptBudgetExceededError(token_count=token_count, max_tokens=max_tokens)
