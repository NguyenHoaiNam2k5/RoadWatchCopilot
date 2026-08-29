"""Tests for Layer 3 fixture loading and replay."""

import asyncio
import json
from pathlib import Path

import pytest

from edge_agent.src.contracts import Layer3_DecisionOutput
from edge_agent.src.layer4.frame_replay import (
    FrameLoadError,
    load_l3_frames,
    replay_l3_frames,
)


def test_loads_and_validates_all_150_mock_frames(
    mock_path: Path,
) -> None:
    frames = load_l3_frames(mock_path)

    assert len(frames) == 150
    assert all(isinstance(frame, Layer3_DecisionOutput) for frame in frames)
    assert [frame.frame_metadata.frame_id for frame in frames] == list(range(1, 151))


def test_rejects_non_list_root(tmp_path: Path) -> None:
    path = tmp_path / "invalid-root.json"
    path.write_text('{"frame_metadata": {}}', encoding="utf-8")

    with pytest.raises(FrameLoadError, match="root must be a JSON list"):
        load_l3_frames(path)


def test_rejects_invalid_item_and_reports_index(tmp_path: Path) -> None:
    path = tmp_path / "invalid-item.json"
    path.write_text(json.dumps([{"bad": "frame"}]), encoding="utf-8")

    with pytest.raises(FrameLoadError, match="index 0"):
        load_l3_frames(path)


def test_fast_replay_calls_callback_without_sleep(mock_frames) -> None:
    observed: list[int] = []
    sleeps: list[float] = []

    async def on_frame(frame: Layer3_DecisionOutput) -> None:
        observed.append(frame.frame_metadata.frame_id)

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    asyncio.run(
        replay_l3_frames(
            mock_frames,
            on_frame,
            realtime=False,
            sleeper=fake_sleep,
        )
    )

    assert observed == list(range(1, 151))
    assert sleeps == []


def test_realtime_replay_uses_timestamp_delta_then_fps_fallback(make_frame) -> None:
    frames = [
        make_frame(1, timestamp=1.0),
        make_frame(2, timestamp=1.2),
        make_frame(3, timestamp=1.1),
    ]
    observed: list[int] = []
    sleeps: list[float] = []

    async def on_frame(frame: Layer3_DecisionOutput) -> None:
        observed.append(frame.frame_metadata.frame_id)

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    asyncio.run(
        replay_l3_frames(
            frames,
            on_frame,
            realtime=True,
            fps=10.0,
            sleeper=fake_sleep,
        )
    )

    assert observed == [1, 2, 3]
    assert sleeps == pytest.approx([0.2, 0.1])


def test_replay_rejects_invalid_fps(make_frame) -> None:
    async def on_frame(_frame: Layer3_DecisionOutput) -> None:
        return None

    with pytest.raises(ValueError, match="fps"):
        asyncio.run(
            replay_l3_frames([make_frame(1)], on_frame, realtime=True, fps=0)
        )


def test_fast_replay_ignores_unused_fps(make_frame) -> None:
    observed: list[int] = []

    async def on_frame(frame: Layer3_DecisionOutput) -> None:
        observed.append(frame.frame_metadata.frame_id)

    asyncio.run(replay_l3_frames([make_frame(1)], on_frame, realtime=False, fps=0))

    assert observed == [1]
