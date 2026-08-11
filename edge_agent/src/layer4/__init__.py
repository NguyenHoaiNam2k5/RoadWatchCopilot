"""Event-driven language warning components for RoadWatch Layer 4."""

from .config import DEFAULT_CONFIG, Layer4Config
from .event_gate import EventGate, GateState
from .models import AlertEvent, GateResult, WarningEventType
from .output_guard import GuardDecision, guard_backend_failure, guard_warning
from .slm_backend import FakeSLMBackend, LlamaServerBackend, SLMBackend
from .tts_backend import FakeTTSBackend, PiperTTSBackend, TTSBackend

__all__ = [
    "AlertEvent",
    "DEFAULT_CONFIG",
    "EventGate",
    "FakeSLMBackend",
    "FakeTTSBackend",
    "GateResult",
    "GateState",
    "GuardDecision",
    "Layer4Config",
    "LlamaServerBackend",
    "PiperTTSBackend",
    "SLMBackend",
    "TTSBackend",
    "WarningEventType",
    "guard_backend_failure",
    "guard_warning",
]
