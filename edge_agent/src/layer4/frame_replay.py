"""Load and replay frame-level Layer 3 output."""

import asyncio
import json
import math
from collections.abc import Awaitable, Callable, Sequence
from pathlib import Path

from pydantic import ValidationError

from ..contracts import Layer3_DecisionOutput

FrameCallback = Callable[[Layer3_DecisionOutput], Awaitable[None]]
AsyncSleeper = Callable[[float], Awaitable[None]]


class FrameLoadError(ValueError):
    """Raised when a replay fixture cannot be decoded or validated."""


def load_l3_frames(path: Path) -> list[Layer3_DecisionOutput]:
    """Read and validate a JSON list of Layer 3 frames from ``path``."""

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise FrameLoadError(f"Unable to read Layer 3 frames from {path}: {exc}") from exc

    if not isinstance(raw, list):
        raise FrameLoadError("Layer 3 replay root must be a JSON list")

    frames: list[Layer3_DecisionOutput] = []
    for index, item in enumerate(raw):
        try:
            frames.append(Layer3_DecisionOutput.model_validate(item))
        except ValidationError as exc:
            raise FrameLoadError(f"Invalid Layer 3 frame at index {index}: {exc}") from exc
    return frames


async def replay_l3_frames(
    frames: Sequence[Layer3_DecisionOutput],
    on_frame: FrameCallback,
    *,
    realtime: bool,
    fps: float = 30.0,
    sleeper: AsyncSleeper = asyncio.sleep,
) -> None:
    """Replay frames in order, optionally preserving valid timestamp deltas.

    The first frame is delivered immediately. In realtime mode, subsequent frames
    wait for their positive timestamp delta, falling back to ``1 / fps`` when the
    delta is zero, negative, or non-finite. ``sleeper`` is injectable for tests.
    """

    if realtime and (not math.isfinite(fps) or fps <= 0):
        raise ValueError("fps must be a finite value greater than zero")

    previous_timestamp: float | None = None
    fallback_delay = 1.0 / fps if realtime else 0.0

    for frame in frames:
        timestamp = frame.frame_metadata.timestamp
        if realtime and previous_timestamp is not None:
            delta = timestamp - previous_timestamp
            delay = delta if math.isfinite(delta) and delta > 0 else fallback_delay
            await sleeper(delay)
        await on_frame(frame)
        previous_timestamp = timestamp
