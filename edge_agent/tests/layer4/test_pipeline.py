"""End-to-end tests for Layer 4 orchestration with deterministic fakes."""

import asyncio
from pathlib import Path

from edge_agent.src.layer4.audio_arbiter import AudioArbiter, FakeAudioPlayer
from edge_agent.src.layer4.event_gate import EventGate
from edge_agent.src.layer4.frame_replay import replay_l3_frames
from edge_agent.src.layer4.orchestrator import Layer4Orchestrator
from edge_agent.src.layer4.slm_backend import (
    FakeSLMBackend,
    SLMUnavailableError,
)
from edge_agent.src.layer4.templates import FALLBACK_WARNINGS
from edge_agent.src.layer4.tts_backend import FakeTTSBackend


class Clock:
    def __init__(self, now: float = 10.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class WordCounter:
    def count(self, text: str) -> int:
        return len(text.split())


def build_pipeline(
    tmp_path: Path,
    *,
    clock: Clock | None = None,
    slm: FakeSLMBackend | None = None,
    player: FakeAudioPlayer | None = None,
    urgent_wav: Path | None = None,
):
    clock = clock or Clock()
    slm = slm or FakeSLMBackend(FALLBACK_WARNINGS["FCW"])
    player = player or FakeAudioPlayer(block=False)
    tts = FakeTTSBackend()
    arbiter = AudioArbiter(player)
    orchestrator = Layer4Orchestrator(
        event_gate=EventGate(monotonic=clock),
        token_counter=WordCounter(),
        slm_backend=slm,
        tts_backend=tts,
        audio_arbiter=arbiter,
        output_dir=tmp_path,
        urgent_wav_path=urgent_wav,
        monotonic=clock,
    )
    return orchestrator, slm, tts, player, arbiter


async def wait_for_play_calls(player: FakeAudioPlayer, count: int) -> None:
    for _ in range(100):
        if len(player.play_calls) >= count:
            return
        await asyncio.sleep(0)
    raise AssertionError(f"Expected {count} play calls, got {len(player.play_calls)}")


def test_full_mock_all_fakes_has_expected_counts(tmp_path: Path, mock_frames) -> None:
    async def scenario() -> None:
        urgent = Path("urgent.wav")
        orchestrator, slm, tts, player, arbiter = build_pipeline(
            tmp_path, urgent_wav=urgent
        )
        try:
            await replay_l3_frames(
                mock_frames, orchestrator.on_l3_frame, realtime=False
            )
            await orchestrator.drain()
            await arbiter.wait_idle()

            metrics = orchestrator.metrics
            assert metrics.frames_received == 150
            assert metrics.alert_events == 1
            assert metrics.critical_transitions == 1
            assert metrics.prompt_calls == 1
            assert metrics.slm_calls == 1
            assert metrics.guard_decisions == 1
            assert metrics.tts_calls == 1
            assert metrics.voice_requests_accepted == 1
            assert metrics.urgent_requests == 1
            assert len(slm.prompts) == 1
            assert tts.texts == [FALLBACK_WARNINGS["FCW"]]
            assert player.play_calls.count(urgent) == 1
        finally:
            await orchestrator.shutdown()

    asyncio.run(scenario())


def test_safe_only_is_silent(tmp_path: Path, mock_frames) -> None:
    async def scenario() -> None:
        orchestrator, slm, tts, player, _arbiter = build_pipeline(tmp_path)
        try:
            await replay_l3_frames(
                mock_frames[:76], orchestrator.on_l3_frame, realtime=False
            )
            await orchestrator.drain()
            assert orchestrator.metrics.alert_events == 0
            assert slm.prompts == []
            assert tts.texts == []
            assert player.play_calls == []
        finally:
            await orchestrator.shutdown()

    asyncio.run(scenario())


def test_repeated_p2_produces_one_voice(tmp_path: Path, make_frame) -> None:
    async def scenario() -> None:
        orchestrator, slm, tts, _player, arbiter = build_pipeline(tmp_path)
        frames = [
            make_frame(index, event="FCW", priority=2, ttc=2.0)
            for index in range(1, 6)
        ]
        try:
            await replay_l3_frames(frames, orchestrator.on_l3_frame, realtime=False)
            await orchestrator.drain()
            await arbiter.wait_idle()
            assert orchestrator.metrics.alert_events == 1
            assert len(slm.prompts) == 1
            assert len(tts.texts) == 1
        finally:
            await orchestrator.shutdown()

    asyncio.run(scenario())


def test_critical_during_slm_wait_cancels_without_tts(tmp_path: Path, make_frame) -> None:
    async def scenario() -> None:
        started = asyncio.Event()
        release = asyncio.Event()

        async def blocking_sleep(_delay: float) -> None:
            started.set()
            await release.wait()

        slm = FakeSLMBackend(
            FALLBACK_WARNINGS["FCW"], delay_seconds=1.0, sleeper=blocking_sleep
        )
        orchestrator, _slm, tts, _player, _arbiter = build_pipeline(
            tmp_path, slm=slm
        )
        try:
            await orchestrator.on_l3_frame(
                make_frame(1, event="FCW", priority=2, ttc=2.0)
            )
            await started.wait()
            await orchestrator.on_l3_frame(
                make_frame(
                    2,
                    event="FCW",
                    priority=1,
                    mute=True,
                    audio="urgent_beep",
                    ttc=0.8,
                )
            )
            await orchestrator.drain()
            assert orchestrator.metrics.slm_calls == 1
            assert orchestrator.metrics.critical_transitions == 1
            assert orchestrator.metrics.tts_calls == 0
            assert tts.texts == []
        finally:
            release.set()
            await orchestrator.shutdown()

    asyncio.run(scenario())


def test_critical_during_playback_stops_voice(tmp_path: Path, make_frame) -> None:
    async def scenario() -> None:
        player = FakeAudioPlayer(block=True)
        orchestrator, _slm, _tts, _player, _arbiter = build_pipeline(
            tmp_path, player=player
        )
        try:
            await orchestrator.on_l3_frame(
                make_frame(1, event="FCW", priority=2, ttc=2.0)
            )
            await orchestrator.drain()
            await wait_for_play_calls(player, 1)
            assert player.is_playing is True

            await orchestrator.on_l3_frame(
                make_frame(2, event="FCW", priority=1, mute=True, ttc=0.8)
            )

            assert player.stop_calls == 1
            assert player.is_playing is False
        finally:
            await orchestrator.shutdown()

    asyncio.run(scenario())


def test_invalid_slm_output_uses_fallback_tts(tmp_path: Path, make_frame) -> None:
    async def scenario() -> None:
        slm = FakeSLMBackend("Xe máy bên phải sẽ va chạm.")
        orchestrator, _slm, tts, _player, arbiter = build_pipeline(
            tmp_path, slm=slm
        )
        try:
            await orchestrator.on_l3_frame(
                make_frame(1, event="FCW", priority=2, ttc=2.0)
            )
            await orchestrator.drain()
            await arbiter.wait_idle()
            assert orchestrator.metrics.fallback_warnings == 1
            assert tts.texts == [FALLBACK_WARNINGS["FCW"]]
        finally:
            await orchestrator.shutdown()

    asyncio.run(scenario())


def test_expired_after_slm_is_dropped(tmp_path: Path, make_frame) -> None:
    async def scenario() -> None:
        clock = Clock()

        async def advance_clock(_delay: float) -> None:
            clock.advance(2.0)

        slm = FakeSLMBackend(
            FALLBACK_WARNINGS["FCW"],
            delay_seconds=1.0,
            sleeper=advance_clock,
        )
        orchestrator, _slm, tts, _player, _arbiter = build_pipeline(
            tmp_path, clock=clock, slm=slm
        )
        try:
            await orchestrator.on_l3_frame(
                make_frame(1, event="FCW", priority=2, ttc=2.0)
            )
            await orchestrator.drain()
            assert orchestrator.metrics.dropped_warnings == 1
            assert orchestrator.metrics.tts_calls == 0
            assert tts.texts == []
        finally:
            await orchestrator.shutdown()

    asyncio.run(scenario())


def test_backend_unavailable_uses_fallback(tmp_path: Path, make_frame) -> None:
    async def scenario() -> None:
        slm = FakeSLMBackend(
            forced_error=SLMUnavailableError("local server unavailable")
        )
        orchestrator, _slm, tts, _player, arbiter = build_pipeline(
            tmp_path, slm=slm
        )
        try:
            await orchestrator.on_l3_frame(
                make_frame(1, event="FCW", priority=2, ttc=2.0)
            )
            await orchestrator.drain()
            await arbiter.wait_idle()
            assert orchestrator.metrics.fallback_warnings == 1
            assert tts.texts == [FALLBACK_WARNINGS["FCW"]]
        finally:
            await orchestrator.shutdown()

    asyncio.run(scenario())


def test_p1_only_uses_urgent_path_without_slm(tmp_path: Path, make_frame) -> None:
    async def scenario() -> None:
        urgent = Path("urgent.wav")
        orchestrator, slm, tts, player, arbiter = build_pipeline(
            tmp_path, urgent_wav=urgent
        )
        try:
            await orchestrator.on_l3_frame(
                make_frame(
                    1,
                    event="FCW",
                    priority=1,
                    mute=True,
                    audio="urgent_beep",
                    ttc=0.8,
                )
            )
            await arbiter.wait_idle()
            assert slm.prompts == []
            assert tts.texts == []
            assert player.play_calls == [urgent]
            assert orchestrator.metrics.urgent_requests == 1
        finally:
            await orchestrator.shutdown()

    asyncio.run(scenario())


def test_recovery_requires_none_and_accepts_new_event(tmp_path: Path, make_frame) -> None:
    async def scenario() -> None:
        orchestrator, slm, tts, _player, arbiter = build_pipeline(tmp_path)
        frames = [
            make_frame(1, event="FCW", priority=2, ttc=2.0),
            make_frame(2, event="FCW", priority=1, mute=True, ttc=0.8),
            make_frame(3, event="FCW", priority=2, ttc=2.0),
            make_frame(4),
            make_frame(5, event="FCW", priority=2, ttc=2.0),
        ]
        try:
            for frame in frames:
                await orchestrator.on_l3_frame(frame)
            await orchestrator.drain()
            await arbiter.wait_idle()
            assert orchestrator.metrics.alert_events == 2
            assert len(slm.prompts) == 2
            assert len(tts.texts) == 2
        finally:
            await orchestrator.shutdown()

    asyncio.run(scenario())
