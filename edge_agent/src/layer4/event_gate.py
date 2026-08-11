"""State machine that converts Layer 3 frames into Layer 4 alert events."""

import logging
import time
from collections.abc import Callable
from enum import Enum
from typing import cast

from ..contracts import Layer3_DecisionOutput
from .config import DEFAULT_CONFIG
from .models import AlertEvent, GateResult, WarningEventType

LOGGER = logging.getLogger(__name__)


class GateState(str, Enum):
    """Episode state retained between Layer 3 frames."""

    IDLE = "idle"
    P2_ACTIVE = "p2_active"
    P1_MUTED = "p1_muted"


class EventGate:
    """Deduplicate frame-level decisions into speech-eligible P2 episodes."""

    def __init__(
        self,
        *,
        alert_ttl_ms: int = DEFAULT_CONFIG.alert_ttl_ms,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        if alert_ttl_ms <= 0:
            raise ValueError("alert_ttl_ms must be greater than zero")
        self._alert_ttl_seconds = alert_ttl_ms / 1_000.0
        self._monotonic = monotonic
        self._state = GateState.IDLE
        self._episode_event: WarningEventType | None = None
        self._last_frame_id: int | None = None
        self._was_muted = False

    @property
    def state(self) -> GateState:
        return self._state

    @property
    def episode_event(self) -> WarningEventType | None:
        return self._episode_event

    @property
    def last_frame_id(self) -> int | None:
        return self._last_frame_id

    def observe(self, frame: Layer3_DecisionOutput) -> GateResult:
        """Observe one frame and return instructions without performing I/O."""

        frame_id = frame.frame_metadata.frame_id
        if self._last_frame_id is not None and frame_id <= self._last_frame_id:
            LOGGER.warning(
                "Ignoring duplicate or out-of-order Layer 3 frame %s after %s",
                frame_id,
                self._last_frame_id,
            )
            return GateResult(ignored_reason="duplicate_or_out_of_order_frame")
        self._last_frame_id = frame_id

        decision = frame.decision_matrix
        active_event = decision.active_event
        is_muted = decision.priority_level == 1 or decision.actuation_signals.mute_slm
        should_play_urgent = (
            is_muted and decision.actuation_signals.audio == "urgent_beep"
        )
        critical_transition = is_muted and not self._was_muted
        self._was_muted = is_muted

        if active_event == "none":
            episode_closed = self._state is not GateState.IDLE
            self._state = GateState.IDLE
            self._episode_event = None
            return GateResult(
                should_mute=is_muted,
                should_play_urgent=should_play_urgent,
                episode_closed=episode_closed,
                critical_transition=critical_transition,
            )

        event_type = cast(WarningEventType, active_event)
        if is_muted:
            self._state = GateState.P1_MUTED
            self._episode_event = event_type
            return GateResult(
                should_mute=True,
                should_play_urgent=should_play_urgent,
                critical_transition=critical_transition,
            )

        if decision.priority_level != 2:
            return GateResult(ignored_reason="event_not_speech_eligible")

        if self._state is GateState.P1_MUTED and self._episode_event == event_type:
            return GateResult(ignored_reason="episode_suppressed_after_critical")

        is_new_episode = (
            self._state is GateState.IDLE or self._episode_event != event_type
        )
        if not is_new_episode:
            return GateResult(ignored_reason="duplicate_p2_episode")

        replaced_episode = self._state is not GateState.IDLE
        if replaced_episode:
            LOGGER.info(
                "Layer 4 event transition without idle: %s -> %s",
                self._episode_event,
                event_type,
            )

        self._state = GateState.P2_ACTIVE
        self._episode_event = event_type
        return GateResult(
            alert=self._build_alert(frame, event_type),
            episode_closed=replaced_episode,
        )

    def _build_alert(
        self,
        frame: Layer3_DecisionOutput,
        event_type: WarningEventType,
    ) -> AlertEvent:
        now = self._monotonic()
        context = frame.passthrough_context
        return AlertEvent(
            source_frame_id=frame.frame_metadata.frame_id,
            source_timestamp=frame.frame_metadata.timestamp,
            event_type=event_type,
            priority_level=2,
            ttc_closest=context.ttc_closest,
            weather=context.scene_understanding.weather,
            lighting=context.scene_understanding.lighting,
            created_monotonic=now,
            expires_monotonic=now + self._alert_ttl_seconds,
        )
