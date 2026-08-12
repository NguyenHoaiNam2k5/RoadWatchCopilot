"""End-to-end, event-driven orchestration for RoadWatch Layer 4."""

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..contracts import Layer3_DecisionOutput
from .audio_arbiter import AudioArbiter
from .event_gate import EventGate
from .models import AlertEvent
from .output_guard import (
    GuardDecision,
    guard_backend_failure,
    guard_warning,
)
from .prompt_generator import PromptBudgetExceededError, TokenCounter, generate_prompt
from .slm_backend import SLMBackend, SLMError
from .tts_backend import TTSBackend, TTSError

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class PipelineMetrics:
    """Functional counters for tests, demos, and acceptance—not benchmarks."""

    frames_received: int = 0
    alert_events: int = 0
    critical_transitions: int = 0
    ignored_frames: int = 0
    prompt_calls: int = 0
    slm_calls: int = 0
    guard_decisions: int = 0
    accepted_warnings: int = 0
    fallback_warnings: int = 0
    dropped_warnings: int = 0
    tts_calls: int = 0
    voice_requests_accepted: int = 0
    urgent_requests: int = 0
    raw_outputs: list[str] = field(default_factory=list)
    final_texts: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class Layer4Orchestrator:
    """Connect Event Gate, SLM, Guard, TTS, and exclusive audio ownership."""

    def __init__(
        self,
        *,
        event_gate: EventGate,
        token_counter: TokenCounter,
        slm_backend: SLMBackend,
        tts_backend: TTSBackend,
        audio_arbiter: AudioArbiter,
        output_dir: Path,
        urgent_wav_path: Path | None = None,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self.event_gate = event_gate
        self.token_counter = token_counter
        self.slm_backend = slm_backend
        self.tts_backend = tts_backend
        self.audio_arbiter = audio_arbiter
        self.output_dir = output_dir
        self.urgent_wav_path = urgent_wav_path
        self.monotonic = monotonic
        self.metrics = PipelineMetrics()

        self._current_alert_task: asyncio.Task[None] | None = None
        self._current_cancel_event: asyncio.Event | None = None
        self._alert_tasks: set[asyncio.Task[None]] = set()
        self._closed = False

    async def on_l3_frame(self, frame: Layer3_DecisionOutput) -> None:
        """Handle one frame without waiting for slow SLM/TTS work to finish."""

        if self._closed:
            raise RuntimeError("Layer4Orchestrator is shut down")
        self.metrics.frames_received += 1

        decision = frame.decision_matrix
        frame_requests_mute = (
            decision.priority_level == 1 or decision.actuation_signals.mute_slm
        )

        # Safety control path always runs before event/prompt/model work.
        if frame_requests_mute:
            self._cancel_current_alert()
            await self.audio_arbiter.mute_voice()

        gate_result = self.event_gate.observe(frame)
        if gate_result.ignored_reason == "duplicate_or_out_of_order_frame":
            self.metrics.ignored_frames += 1
        if gate_result.critical_transition:
            self.metrics.critical_transitions += 1

        if (
            gate_result.critical_transition
            and gate_result.should_play_urgent
            and self.urgent_wav_path is not None
        ):
            if await self.audio_arbiter.play_urgent(self.urgent_wav_path):
                self.metrics.urgent_requests += 1

        if not gate_result.should_mute:
            await self.audio_arbiter.unmute_voice()

        if gate_result.alert is None:
            return

        self.metrics.alert_events += 1
        self._schedule_alert(gate_result.alert)
        # Let the background task reach its first async boundary without making
        # the frame callback wait for inference.
        await asyncio.sleep(0)

    async def drain(self) -> None:
        """Wait for all currently scheduled alert processing tasks."""

        while self._alert_tasks:
            tasks = tuple(self._alert_tasks)
            await asyncio.gather(*tasks, return_exceptions=True)
            self._alert_tasks.difference_update(task for task in tasks if task.done())

    async def shutdown(self) -> None:
        """Idempotently cancel alert work and release audio ownership."""

        if self._closed:
            return
        self._closed = True
        self._cancel_current_alert()
        for task in tuple(self._alert_tasks):
            task.cancel()
        if self._alert_tasks:
            await asyncio.gather(*tuple(self._alert_tasks), return_exceptions=True)
        await self.audio_arbiter.shutdown()

    def _schedule_alert(self, event: AlertEvent) -> None:
        self._cancel_current_alert()
        cancel_event = asyncio.Event()
        task = asyncio.create_task(self._process_alert(event, cancel_event))
        self._current_alert_task = task
        self._current_cancel_event = cancel_event
        self._alert_tasks.add(task)
        task.add_done_callback(self._on_alert_done)

    def _cancel_current_alert(self) -> None:
        if self._current_cancel_event is not None:
            self._current_cancel_event.set()
        if self._current_alert_task is not None and not self._current_alert_task.done():
            self._current_alert_task.cancel()
        self._current_alert_task = None
        self._current_cancel_event = None

    def _on_alert_done(self, task: asyncio.Task[None]) -> None:
        self._alert_tasks.discard(task)
        if self._current_alert_task is task:
            self._current_alert_task = None
            self._current_cancel_event = None

    async def _process_alert(
        self, event: AlertEvent, cancel_event: asyncio.Event
    ) -> None:
        try:
            if self._should_drop(event, cancel_event):
                return
            self.metrics.prompt_calls += 1
            prompt = generate_prompt(event, self.token_counter)

            if self._should_drop(event, cancel_event):
                return
            self.metrics.slm_calls += 1
            try:
                raw_warning = await self.slm_backend.generate(prompt, cancel_event)
            except asyncio.CancelledError:
                return
            except SLMError as exc:
                if cancel_event.is_set():
                    return
                guard_decision = guard_backend_failure(
                    event,
                    muted=cancel_event.is_set(),
                    now_monotonic=self.monotonic(),
                    reason=_exception_reason(exc),
                )
            except Exception:
                LOGGER.exception("Unexpected SLM backend failure")
                if cancel_event.is_set():
                    return
                guard_decision = guard_backend_failure(
                    event,
                    muted=False,
                    now_monotonic=self.monotonic(),
                    reason="slm_internal_error",
                )
            else:
                if cancel_event.is_set():
                    return
                self.metrics.raw_outputs.append(raw_warning)
                LOGGER.info("Layer 4 raw SLM output: %r", raw_warning)
                try:
                    guard_decision = guard_warning(
                        raw_warning,
                        event,
                        muted=cancel_event.is_set(),
                        now_monotonic=self.monotonic(),
                    )
                except Exception:
                    LOGGER.exception("Output Guard failed internally")
                    guard_decision = guard_backend_failure(
                        event,
                        muted=cancel_event.is_set(),
                        now_monotonic=self.monotonic(),
                        reason="guard_internal_error",
                    )

            self._record_guard_decision(guard_decision)
            if guard_decision.action == "drop" or guard_decision.text is None:
                return
            if self._should_drop(event, cancel_event):
                return

            self.metrics.tts_calls += 1
            output_path = self._output_path(event)
            try:
                wav_path = await self.tts_backend.synthesize(
                    guard_decision.text, output_path
                )
            except asyncio.CancelledError:
                return
            except TTSError:
                LOGGER.exception("TTS synthesis failed")
                return

            if self._should_drop(event, cancel_event):
                return
            accepted = await self.audio_arbiter.play_voice(
                wav_path,
                event_key=f"{event.source_frame_id}:{event.event_type}",
            )
            if accepted:
                self.metrics.voice_requests_accepted += 1
        except PromptBudgetExceededError:
            LOGGER.exception("Layer 4 prompt exceeded its configured token budget")
        except asyncio.CancelledError:
            return

    def _record_guard_decision(self, decision: GuardDecision) -> None:
        self.metrics.guard_decisions += 1
        if decision.action == "accept":
            self.metrics.accepted_warnings += 1
        elif decision.action == "fallback":
            self.metrics.fallback_warnings += 1
        else:
            self.metrics.dropped_warnings += 1
        if decision.text is not None:
            self.metrics.final_texts.append(decision.text)
        LOGGER.info(
            "Layer 4 guard action=%s reason=%s final=%r",
            decision.action,
            decision.reason,
            decision.text,
        )

    def _should_drop(self, event: AlertEvent, cancel_event: asyncio.Event) -> bool:
        return cancel_event.is_set() or self.monotonic() >= event.expires_monotonic

    def _output_path(self, event: AlertEvent) -> Path:
        return self.output_dir / (
            f"warning-{event.source_frame_id}-{event.event_type.lower()}.wav"
        )


def _exception_reason(exc: SLMError) -> str:
    reasons = {
        "SLMUnavailableError": "slm_unavailable",
        "SLMTimeoutError": "slm_timeout",
        "SLMCancelledError": "slm_cancelled",
        "SLMInvalidResponseError": "slm_invalid_response",
    }
    return reasons.get(type(exc).__name__, "slm_backend_failure")
