"""Configuration defaults shared by Layer 4 components."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Layer4Config:
    """Small, environment-independent configuration for Layer 4."""

    alert_ttl_ms: int = 1_500
    max_prompt_tokens: int = 100
    max_warning_words: int = 12

    def __post_init__(self) -> None:
        if self.alert_ttl_ms <= 0:
            raise ValueError("alert_ttl_ms must be greater than zero")
        if self.max_prompt_tokens <= 0:
            raise ValueError("max_prompt_tokens must be greater than zero")
        if self.max_warning_words <= 0:
            raise ValueError("max_warning_words must be greater than zero")


DEFAULT_CONFIG = Layer4Config()
