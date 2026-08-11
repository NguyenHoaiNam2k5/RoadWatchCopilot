"""Integration tests for Prompt -> SLM -> Guard without TTS."""

import asyncio

import pytest

from edge_agent.src.layer4.models import AlertEvent
from edge_agent.src.layer4.output_guard import guard_warning
from edge_agent.src.layer4.prompt_generator import generate_prompt
from edge_agent.src.layer4.slm_backend import FakeSLMBackend
from edge_agent.src.layer4.templates import FALLBACK_WARNINGS


class WordCounter:
    def count(self, text: str) -> int:
        return len(text.split())


def make_event(event_type: str) -> AlertEvent:
    return AlertEvent(
        source_frame_id=1,
        source_timestamp=1.0,
        event_type=event_type,
        ttc_closest=2.0,
        weather="clear",
        lighting="day",
        created_monotonic=10.0,
        expires_monotonic=11.5,
    )


@pytest.mark.parametrize("event_type", ["FCW", "LDW", "Cut-in"])
def test_valid_fake_output_is_accepted_for_every_event(event_type: str) -> None:
    event = make_event(event_type)
    prompt = generate_prompt(event, WordCounter())
    raw = asyncio.run(
        FakeSLMBackend(FALLBACK_WARNINGS[event_type]).generate(
            prompt, asyncio.Event()
        )
    )

    decision = guard_warning(raw, event, muted=False, now_monotonic=10.1)

    assert decision.action == "accept"
    assert decision.text == FALLBACK_WARNINGS[event_type]


def test_invalid_fake_output_uses_fallback() -> None:
    event = make_event("FCW")
    prompt = generate_prompt(event, WordCounter())
    raw = asyncio.run(FakeSLMBackend("Xe máy bên phải.").generate(prompt, asyncio.Event()))

    decision = guard_warning(raw, event, muted=False, now_monotonic=10.1)

    assert decision.action == "fallback"
    assert decision.text == FALLBACK_WARNINGS["FCW"]


def test_cancel_after_generate_before_guard_drops_output() -> None:
    event = make_event("FCW")
    raw = asyncio.run(
        FakeSLMBackend(FALLBACK_WARNINGS["FCW"]).generate(
            generate_prompt(event, WordCounter()), asyncio.Event()
        )
    )

    decision = guard_warning(raw, event, muted=True, now_monotonic=10.1)

    assert decision.action == "drop"
    assert decision.text is None
