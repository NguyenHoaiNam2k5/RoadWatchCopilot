"""Configuration defaults shared by Layer 4 components."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Layer4Config:
    """Small, environment-independent configuration for Layer 4."""

    alert_ttl_ms: int = 1_500
    max_prompt_tokens: int = 100
    max_warning_words: int = 12
    slm_max_output_tokens: int = 32
    slm_temperature: float = 0.1
    slm_request_timeout_seconds: float = 15.0
    tts_timeout_seconds: float = 30.0
    mute_watcher_poll_seconds: float = 0.02

    def __post_init__(self) -> None:
        if self.alert_ttl_ms <= 0:
            raise ValueError("alert_ttl_ms must be greater than zero")
        if self.max_prompt_tokens <= 0:
            raise ValueError("max_prompt_tokens must be greater than zero")
        if self.max_warning_words <= 0:
            raise ValueError("max_warning_words must be greater than zero")
        if self.slm_max_output_tokens <= 0:
            raise ValueError("slm_max_output_tokens must be greater than zero")
        if self.slm_temperature < 0:
            raise ValueError("slm_temperature cannot be negative")
        if self.slm_request_timeout_seconds <= 0:
            raise ValueError("slm_request_timeout_seconds must be greater than zero")
        if self.tts_timeout_seconds <= 0:
            raise ValueError("tts_timeout_seconds must be greater than zero")
        if self.mute_watcher_poll_seconds <= 0:
            raise ValueError("mute_watcher_poll_seconds must be greater than zero")


DEFAULT_CONFIG = Layer4Config()
