"""File-based mute adapter for manual tests only, not production transport."""

import asyncio
import os
import tempfile
from collections.abc import Awaitable, Callable
from pathlib import Path

from pydantic import ValidationError

from ..contracts import Layer3_DecisionOutput
from .config import DEFAULT_CONFIG

MuteCallback = Callable[[bool], Awaitable[None]]


class FileMuteWatcher:
    """Poll a single-frame runtime state file and emit mute changes."""

    def __init__(
        self,
        path: Path,
        on_change: MuteCallback,
        *,
        poll_seconds: float = DEFAULT_CONFIG.mute_watcher_poll_seconds,
    ) -> None:
        if poll_seconds <= 0:
            raise ValueError("poll_seconds must be greater than zero")
        self.path = path
        self.on_change = on_change
        self.poll_seconds = poll_seconds
        self._last_mute: bool | None = None

    async def run(self, stop_event: asyncio.Event) -> None:
        """Watch until ``stop_event`` is set; invalid intermediate JSON is ignored."""

        while not stop_event.is_set():
            frame = self._read_frame()
            if frame is not None:
                muted = frame.decision_matrix.actuation_signals.mute_slm
                if self._last_mute is None:
                    self._last_mute = muted
                elif muted != self._last_mute:
                    self._last_mute = muted
                    await self.on_change(muted)
            try:
                await asyncio.wait_for(
                    stop_event.wait(), timeout=self.poll_seconds
                )
            except TimeoutError:
                pass

    def _read_frame(self) -> Layer3_DecisionOutput | None:
        try:
            return Layer3_DecisionOutput.model_validate_json(
                self.path.read_text(encoding="utf-8")
            )
        except (OSError, UnicodeError, ValidationError, ValueError):
            return None


def write_runtime_state_atomic(
    path: Path, frame: Layer3_DecisionOutput
) -> None:
    """Atomically replace a manual-test runtime state with one validated frame."""

    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_file.write(frame.model_dump_json())
            temp_file.flush()
            os.fsync(temp_file.fileno())
            temp_path = Path(temp_file.name)
        os.replace(temp_path, path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()
