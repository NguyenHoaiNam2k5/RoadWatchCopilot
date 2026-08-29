"""Internal models owned by Layer 4.

These models deliberately do not extend or write back to the Layer 3 contract.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

WarningEventType = Literal["FCW", "LDW", "Cut-in"]


class AlertEvent(BaseModel):
    """A speech-eligible P2 episode derived from a Layer 3 frame."""

    model_config = ConfigDict(frozen=True)

    source_frame_id: int
    source_timestamp: float
    event_type: WarningEventType
    priority_level: Literal[2] = 2
    ttc_closest: float
    weather: str
    lighting: str
    created_monotonic: float
    expires_monotonic: float


class GateResult(BaseModel):
    """Side-effect-free instructions emitted for one observed frame."""

    model_config = ConfigDict(frozen=True)

    alert: AlertEvent | None = None
    should_mute: bool = False
    should_play_urgent: bool = False
    episode_closed: bool = False
    critical_transition: bool = False
    ignored_reason: str | None = None
