"""Exclusive ownership and priority arbitration for Layer 4 audio playback."""

import asyncio
import logging
from collections.abc import Sequence
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

LOGGER = logging.getLogger(__name__)
PlaybackKind = Literal["voice", "urgent"]


class AudioPlayerError(RuntimeError):
    """Base class for typed playback failures."""


class AudioPlayerUnavailableError(AudioPlayerError):
    """The configured local playback process could not be started."""


class AudioPlaybackError(AudioPlayerError):
    """The player returned an unsuccessful result."""


class AudioPlayer(Protocol):
    """Interruptible audio device/process abstraction."""

    async def play(self, path: Path) -> None:
        """Play until completion or until ``stop`` acknowledges interruption."""

    async def stop(self) -> None:
        """Stop current playback and acknowledge when it can no longer continue."""

    @property
    def is_playing(self) -> bool:
        """Whether the player currently owns an active playback operation."""


class FakeAudioPlayer:
    """Deterministic blocking player controlled by tests without wall-clock waits."""

    def __init__(
        self,
        *,
        block: bool = True,
        forced_error: Exception | None = None,
    ) -> None:
        self.block = block
        self.forced_error = forced_error
        self.play_calls: list[Path] = []
        self.stop_calls = 0
        self.concurrent_playbacks = 0
        self.max_concurrent_playbacks = 0
        self._is_playing = False
        self._finish_event: asyncio.Event | None = None

    @property
    def is_playing(self) -> bool:
        return self._is_playing

    async def play(self, path: Path) -> None:
        self.play_calls.append(path)
        self.concurrent_playbacks += 1
        self.max_concurrent_playbacks = max(
            self.max_concurrent_playbacks, self.concurrent_playbacks
        )
        self._is_playing = True
        finish_event = asyncio.Event()
        self._finish_event = finish_event
        try:
            if self.forced_error is not None:
                raise self.forced_error
            if self.block:
                await finish_event.wait()
        finally:
            self.concurrent_playbacks -= 1
            self._is_playing = False
            if self._finish_event is finish_event:
                self._finish_event = None

    async def stop(self) -> None:
        self.stop_calls += 1
        if self._finish_event is not None:
            self._finish_event.set()

    def complete(self) -> None:
        """Allow the active fake playback to finish naturally."""

        if self._finish_event is not None:
            self._finish_event.set()


class SubprocessAudioPlayer:
    """Configurable shell-free player suitable for ffplay/aplay-style commands."""

    def __init__(self, command: Sequence[str], *, stop_timeout_seconds: float = 1.0) -> None:
        if not command:
            raise ValueError("audio player command cannot be empty")
        if stop_timeout_seconds <= 0:
            raise ValueError("stop_timeout_seconds must be greater than zero")
        self.command = tuple(command)
        self.stop_timeout_seconds = stop_timeout_seconds
        self._process: asyncio.subprocess.Process | None = None

    @property
    def is_playing(self) -> bool:
        return self._process is not None and self._process.returncode is None

    async def play(self, path: Path) -> None:
        if self.is_playing:
            raise AudioPlaybackError("player is already active")
        args = [part.replace("{path}", str(path)) for part in self.command]
        if not any("{path}" in part for part in self.command):
            args.append(str(path))
        try:
            process = await asyncio.create_subprocess_exec(
                *args,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
        except (OSError, ValueError) as exc:
            raise AudioPlayerUnavailableError(
                f"Unable to start audio player: {exc}"
            ) from exc
        self._process = process
        try:
            _stdout, stderr = await process.communicate()
            if process.returncode != 0:
                detail = stderr.decode("utf-8", errors="replace").strip()
                raise AudioPlaybackError(
                    f"Audio player exited with code {process.returncode}: "
                    f"{detail or 'no stderr'}"
                )
        finally:
            if self._process is process:
                self._process = None

    async def stop(self) -> None:
        process = self._process
        if process is None or process.returncode is not None:
            return
        try:
            process.terminate()
        except ProcessLookupError:
            return
        try:
            await asyncio.wait_for(
                process.wait(), timeout=self.stop_timeout_seconds
            )
        except TimeoutError:
            process.kill()
            await process.wait()


@dataclass(frozen=True, slots=True)
class _PlaybackRequest:
    path: Path
    kind: PlaybackKind
    event_key: str
    generation: int


class AudioArbiter:
    """Serialize voice playback and let urgent audio preempt it safely."""

    def __init__(self, player: AudioPlayer) -> None:
        self._player = player
        self._lock = asyncio.Lock()
        self._current_task: asyncio.Task[None] | None = None
        self._current_kind: PlaybackKind | None = None
        self._current_event_key: str | None = None
        self._pending_voice: _PlaybackRequest | None = None
        self._generation = 0
        self._muted = False
        self._preempting = False
        self._shutdown = False

    @property
    def muted(self) -> bool:
        return self._muted

    @property
    def current_kind(self) -> PlaybackKind | None:
        return self._current_kind

    @property
    def pending_voice_count(self) -> int:
        return int(self._pending_voice is not None)

    async def play_voice(self, wav_path: Path, event_key: str) -> bool:
        """Start or queue at most one non-urgent voice request."""

        if not event_key:
            raise ValueError("event_key cannot be empty")
        async with self._lock:
            if self._muted or self._shutdown or self._preempting:
                return False
            if event_key in {self._current_event_key, self._pending_event_key()}:
                return False
            request = _PlaybackRequest(
                path=wav_path,
                kind="voice",
                event_key=event_key,
                generation=self._generation,
            )
            if self._current_task is not None and not self._current_task.done():
                if self._pending_voice is not None:
                    return False
                self._pending_voice = request
                return True
            self._start_locked(request)
            return True

    async def play_urgent(self, wav_path: Path) -> bool:
        """Preempt voice/pending work and start urgent audio."""

        async with self._lock:
            if self._shutdown:
                return False
            self._preempting = True
            self._generation += 1
            self._pending_voice = None
            old_task = self._detach_current_locked()

        await self._stop_and_cancel(old_task)

        async with self._lock:
            self._preempting = False
            if self._shutdown:
                return False
            self._start_locked(
                _PlaybackRequest(
                    path=wav_path,
                    kind="urgent",
                    event_key=f"urgent:{self._generation}",
                    generation=self._generation,
                )
            )
            return True

    async def mute_voice(self) -> None:
        """Stop current voice, purge pending voice, and prevent old resumption."""

        async with self._lock:
            self._muted = True
            self._generation += 1
            self._pending_voice = None
            if self._current_kind == "voice":
                self._preempting = True
                old_task = self._detach_current_locked()
            else:
                old_task = None

        await self._stop_and_cancel(old_task)
        async with self._lock:
            self._preempting = False

    async def unmute_voice(self) -> None:
        """Allow future events without restoring any purged request."""

        async with self._lock:
            if not self._shutdown:
                self._muted = False

    async def wait_idle(self) -> None:
        """Wait until current and pending playback have completed."""

        while True:
            async with self._lock:
                if self._current_task is None and self._pending_voice is None:
                    return
            await asyncio.sleep(0.01)

    async def shutdown(self) -> None:
        """Idempotently stop all playback and reject future requests."""

        async with self._lock:
            if self._shutdown:
                return
            self._shutdown = True
            self._muted = True
            self._preempting = True
            self._generation += 1
            self._pending_voice = None
            old_task = self._detach_current_locked()
        await self._stop_and_cancel(old_task)

    def _pending_event_key(self) -> str | None:
        return self._pending_voice.event_key if self._pending_voice else None

    def _start_locked(self, request: _PlaybackRequest) -> None:
        self._current_kind = request.kind
        self._current_event_key = request.event_key
        self._current_task = asyncio.create_task(self._run_playback(request))

    def _detach_current_locked(self) -> asyncio.Task[None] | None:
        task = self._current_task
        self._current_task = None
        self._current_kind = None
        self._current_event_key = None
        return task

    async def _stop_and_cancel(self, task: asyncio.Task[None] | None) -> None:
        if task is None:
            return
        await self._player.stop()
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task

    async def _run_playback(self, request: _PlaybackRequest) -> None:
        task = asyncio.current_task()
        try:
            await self._player.play(request.path)
        except asyncio.CancelledError:
            raise
        except Exception:
            LOGGER.exception("Audio playback failed for %s", request.path)
        finally:
            async with self._lock:
                if self._current_task is task:
                    self._current_task = None
                    self._current_kind = None
                    self._current_event_key = None
                    pending = self._pending_voice
                    self._pending_voice = None
                    if (
                        pending is not None
                        and not self._muted
                        and not self._shutdown
                        and not self._preempting
                        and pending.generation == self._generation
                    ):
                        self._start_locked(pending)
