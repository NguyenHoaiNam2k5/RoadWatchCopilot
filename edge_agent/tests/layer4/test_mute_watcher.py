"""Tests for the manual-only file mute watcher."""

import asyncio
from pathlib import Path

from edge_agent.src.layer4.mute_watcher import (
    FileMuteWatcher,
    write_runtime_state_atomic,
)


async def _wait_for_callback(event: asyncio.Event) -> None:
    await asyncio.wait_for(event.wait(), timeout=1.0)


def test_watcher_emits_changes_ignores_invalid_json_and_stops(
    tmp_path: Path, make_frame
) -> None:
    async def scenario() -> None:
        state_path = tmp_path / "runtime-state.json"
        write_runtime_state_atomic(state_path, make_frame(1, mute=False))
        changes: list[bool] = []
        changed = asyncio.Event()

        async def on_change(muted: bool) -> None:
            changes.append(muted)
            changed.set()

        stop_event = asyncio.Event()
        watcher = FileMuteWatcher(state_path, on_change, poll_seconds=0.001)
        task = asyncio.create_task(watcher.run(stop_event))
        for _ in range(5):
            await asyncio.sleep(0.001)
        assert changes == []

        write_runtime_state_atomic(
            state_path,
            make_frame(2, event="FCW", priority=1, mute=True),
        )
        await _wait_for_callback(changed)
        assert changes == [True]

        changed.clear()
        state_path.write_text("{", encoding="utf-8")
        for _ in range(5):
            await asyncio.sleep(0.001)
        assert changes == [True]

        write_runtime_state_atomic(state_path, make_frame(3, mute=False))
        await _wait_for_callback(changed)
        assert changes == [True, False]

        changed.clear()
        write_runtime_state_atomic(state_path, make_frame(4, mute=False))
        for _ in range(5):
            await asyncio.sleep(0.001)
        assert changes == [True, False]

        stop_event.set()
        await asyncio.wait_for(task, timeout=1.0)

    asyncio.run(scenario())
