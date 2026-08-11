"""Tests for deterministic and grounded prompt rendering."""

import pytest

from edge_agent.src.layer4.models import AlertEvent
from edge_agent.src.layer4.prompt_generator import (
    PromptBudgetExceededError,
    generate_prompt,
)


class WordCounter:
    def count(self, text: str) -> int:
        return len(text.split())


def make_event(
    event_type="FCW",
    *,
    ttc=2.04,
    weather="clear",
    lighting="day",
) -> AlertEvent:
    return AlertEvent(
        source_frame_id=77,
        source_timestamp=123.0,
        event_type=event_type,
        ttc_closest=ttc,
        weather=weather,
        lighting=lighting,
        created_monotonic=10.0,
        expires_monotonic=11.5,
    )


def test_prompt_uses_only_speech_relevant_event_semantics() -> None:
    prompt = generate_prompt(
        make_event(weather="rainy", lighting="night"), WordCounter()
    )

    assert "Ý bắt buộc: nguy cơ va chạm phía trước" in prompt
    assert "TTC" not in prompt
    assert "trời mưa" not in prompt
    assert "ban đêm" not in prompt
    assert "tiếng Việt" in prompt
    assert 'bắt đầu bằng "Chú ý"' in prompt
    assert "ra lệnh" in prompt


def test_clear_day_context_is_pruned() -> None:
    prompt = generate_prompt(make_event(), WordCounter())

    assert "clear" not in prompt
    assert "day" not in prompt
    assert "trời mưa" not in prompt
    assert "ban đêm" not in prompt


@pytest.mark.parametrize("event_type", ["LDW", "Cut-in"])
def test_prompt_does_not_invent_object_direction_or_distance(event_type) -> None:
    prompt = generate_prompt(make_event(event_type), WordCounter())
    lowered = prompt.lower()

    expected_semantics = {
        "LDW": "Ý bắt buộc: xe đang lệch làn",
        "Cut-in": "Ý bắt buộc: phương tiện đang nhập làn",
    }
    assert expected_semantics[event_type] in prompt
    for unsupported in ("xe máy", "ô tô", "bên trái", "bên phải", " mét"):
        assert unsupported not in lowered


def test_prompt_is_deterministic_and_does_not_expose_numeric_context() -> None:
    event = make_event(ttc=1.26, weather="foggy", lighting="twilight")

    first = generate_prompt(event, WordCounter())
    second = generate_prompt(event, WordCounter())

    assert first == second
    assert "TTC" not in first
    assert "1.3" not in first
    assert "sương mù" not in first
    assert "chạng vạng" not in first


def test_event_semantics_are_preserved_without_optional_context() -> None:
    prompt = generate_prompt(
        make_event(weather="rainy", lighting="night"), WordCounter()
    )

    assert "Ý bắt buộc: nguy cơ va chạm phía trước" in prompt
    assert "TTC" not in prompt


def test_typed_error_when_minimal_prompt_exceeds_budget() -> None:
    class AlwaysTooLarge:
        def count(self, _text: str) -> int:
            return 101

    with pytest.raises(PromptBudgetExceededError) as exc_info:
        generate_prompt(make_event(), AlwaysTooLarge(), max_tokens=100)

    assert exc_info.value.token_count == 101
    assert exc_info.value.max_tokens == 100


def test_rendered_prompt_obeys_injected_budget() -> None:
    counter = WordCounter()
    prompt = generate_prompt(
        make_event(weather="rainy", lighting="night"), counter, max_tokens=40
    )

    assert counter.count(prompt) <= 40
