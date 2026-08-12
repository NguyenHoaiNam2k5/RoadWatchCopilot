"""Tests for exclusive playback, mute, queue purge, and urgent preemption."""

import asyncio
from pathlib import Path

from edge_agent.src.layer4.audio_arbiter import (
    AudioArbiter,
    AudioPlaybackError,
    FakeAudioPlayer,
)


async def _wait_for_calls(player: FakeAudioPlayer, count: int) -> None:
    for _ in range(100):
        if len(player.play_calls) >= count:
            return
        await asyncio.sleep(0)
    raise AssertionError(f"Expected {count} play calls, got {len(player.play_calls)}")


async def _wait_until_idle(arbiter: AudioArbiter) -> None:
    for _ in range(100):
        if arbiter.current_kind is None:
            return
        await asyncio.sleep(0)
    raise AssertionError("Audio arbiter did not become idle")


def test_valid_voice_is_played() -> None:
    async def scenario() -> None:
        player = FakeAudioPlayer()
        arbiter = AudioArbiter(player)
        path = Path("voice.wav")

        assert await arbiter.play_voice(path, "event-1") is True
        await _wait_for_calls(player, 1)
        assert player.play_calls == [path]
        player.complete()
        await _wait_until_idle(arbiter)
        await arbiter.shutdown()

    asyncio.run(scenario())


def test_mute_before_play_rejects_voice() -> None:
    async def scenario() -> None:
        player = FakeAudioPlayer()
        arbiter = AudioArbiter(player)
        await arbiter.mute_voice()

        assert await arbiter.play_voice(Path("voice.wav"), "event-1") is False
        assert player.play_calls == []
        await arbiter.shutdown()

    asyncio.run(scenario())


def test_mute_during_play_stops_voice_and_is_idempotent() -> None:
    async def scenario() -> None:
        player = FakeAudioPlayer()
        arbiter = AudioArbiter(player)
        await arbiter.play_voice(Path("voice.wav"), "event-1")
        await _wait_for_calls(player, 1)

        await arbiter.mute_voice()
        await arbiter.mute_voice()

        assert player.stop_calls == 1
        assert player.is_playing is False
        assert arbiter.current_kind is None
        await arbiter.shutdown()

    asyncio.run(scenario())


def test_mute_purges_pending_and_unmute_does_not_resume_old_voice() -> None:
    async def scenario() -> None:
        player = FakeAudioPlayer()
        arbiter = AudioArbiter(player)
        await arbiter.play_voice(Path("first.wav"), "event-1")
        await _wait_for_calls(player, 1)
        assert await arbiter.play_voice(Path("pending.wav"), "event-2") is True
        assert arbiter.pending_voice_count == 1

        await arbiter.mute_voice()
        await arbiter.unmute_voice()
        for _ in range(5):
            await asyncio.sleep(0)

        assert player.play_calls == [Path("first.wav")]
        assert arbiter.pending_voice_count == 0
        assert await arbiter.play_voice(Path("new.wav"), "event-3") is True
        await _wait_for_calls(player, 2)
        assert player.play_calls[-1] == Path("new.wav")
        await arbiter.shutdown()

    asyncio.run(scenario())


def test_urgent_preempts_voice_and_pending_work() -> None:
    async def scenario() -> None:
        player = FakeAudioPlayer()
        arbiter = AudioArbiter(player)
        await arbiter.play_voice(Path("voice.wav"), "event-1")
        await _wait_for_calls(player, 1)
        await arbiter.play_voice(Path("pending.wav"), "event-2")

        assert await arbiter.play_urgent(Path("urgent.wav")) is True
        await _wait_for_calls(player, 2)

        assert player.stop_calls == 1
        assert player.play_calls == [Path("voice.wav"), Path("urgent.wav")]
        assert arbiter.pending_voice_count == 0
        player.complete()
        await _wait_until_idle(arbiter)
        await arbiter.shutdown()

    asyncio.run(scenario())


def test_two_voices_never_overlap() -> None:
    async def scenario() -> None:
        player = FakeAudioPlayer()
        arbiter = AudioArbiter(player)
        await arbiter.play_voice(Path("first.wav"), "event-1")
        await _wait_for_calls(player, 1)
        await arbiter.play_voice(Path("second.wav"), "event-2")

        player.complete()
        await _wait_for_calls(player, 2)
        assert player.max_concurrent_playbacks == 1
        player.complete()
        await _wait_until_idle(arbiter)
        await arbiter.shutdown()

    asyncio.run(scenario())


def test_player_error_does_not_leave_arbiter_stuck() -> None:
    async def scenario() -> None:
        player = FakeAudioPlayer(
            block=False, forced_error=AudioPlaybackError("forced")
        )
        arbiter = AudioArbiter(player)
        await arbiter.play_voice(Path("broken.wav"), "event-1")
        await _wait_for_calls(player, 1)
        await _wait_until_idle(arbiter)

        player.forced_error = None
        assert await arbiter.play_voice(Path("healthy.wav"), "event-2") is True
        await _wait_for_calls(player, 2)
        await _wait_until_idle(arbiter)
        await arbiter.shutdown()

    asyncio.run(scenario())


def test_shutdown_stops_playback_and_is_idempotent() -> None:
    async def scenario() -> None:
        player = FakeAudioPlayer()
        arbiter = AudioArbiter(player)
        await arbiter.play_voice(Path("voice.wav"), "event-1")
        await _wait_for_calls(player, 1)

        await arbiter.shutdown()
        await arbiter.shutdown()

        assert player.stop_calls == 1
        assert player.is_playing is False
        assert await arbiter.play_voice(Path("later.wav"), "event-2") is False

    asyncio.run(scenario())
