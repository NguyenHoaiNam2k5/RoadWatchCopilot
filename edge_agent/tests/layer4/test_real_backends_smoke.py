"""Opt-in smoke tests for locally pre-staged llama.cpp and Piper artifacts."""

import asyncio
import os
import time
from pathlib import Path

import pytest

from edge_agent.src.layer4.models import AlertEvent
from edge_agent.src.layer4.output_guard import guard_warning
from edge_agent.src.layer4.prompt_generator import generate_prompt
from edge_agent.src.layer4.slm_backend import LlamaServerBackend
from edge_agent.src.layer4.tts_backend import PiperTTSBackend, validate_wav


class _WordCounter:
    def count(self, text: str) -> int:
        return len(text.split())


@pytest.mark.skipif(
    os.getenv("L4_RUN_REAL_SLM") != "1",
    reason="set L4_RUN_REAL_SLM=1 with a local llama-server to run",
)
def test_real_local_llama_server_smoke() -> None:
    async def scenario() -> None:
        now = time.monotonic()
        event = AlertEvent(
            source_frame_id=1,
            source_timestamp=time.time(),
            event_type="FCW",
            ttc_closest=2.0,
            weather="rainy",
            lighting="night",
            created_monotonic=now,
            expires_monotonic=now + 30.0,
        )
        prompt = generate_prompt(event, _WordCounter())
        backend = LlamaServerBackend(
            os.getenv("SLM_BASE_URL", "http://127.0.0.1:8080"),
            model=os.getenv("SLM_MODEL", "local"),
        )

        assert await backend.count_prompt_tokens(prompt) <= 100
        warning = await backend.generate(prompt, asyncio.Event())
        decision = guard_warning(
            warning, event, muted=False, now_monotonic=time.monotonic()
        )
        assert decision.action in {"accept", "fallback"}
        assert decision.text

    asyncio.run(scenario())


@pytest.mark.skipif(
    os.getenv("L4_RUN_REAL_PIPER") != "1",
    reason="set L4_RUN_REAL_PIPER=1 with local Piper paths to run",
)
def test_real_local_piper_smoke(tmp_path: Path) -> None:
    binary = os.getenv("PIPER_BIN_PATH")
    model = os.getenv("PIPER_MODEL_PATH")
    if not binary or not model:
        pytest.skip("PIPER_BIN_PATH and PIPER_MODEL_PATH are required")
    config = os.getenv("PIPER_MODEL_CONFIG_PATH")
    backend = PiperTTSBackend(
        Path(binary),
        Path(model),
        model_config_path=Path(config) if config else None,
    )
    output = tmp_path / "piper-smoke.wav"

    result = asyncio.run(
        backend.synthesize("Chú ý nguy cơ va chạm phía trước.", output)
    )

    assert validate_wav(result) == output
