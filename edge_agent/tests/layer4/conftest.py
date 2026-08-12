"""Shared fixtures for Layer 4 tests."""

from collections.abc import Callable
from pathlib import Path

import pytest

from edge_agent.src.contracts import Layer3_DecisionOutput
from edge_agent.src.layer4.frame_replay import load_l3_frames


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


@pytest.fixture(scope="session")
def mock_path(repo_root: Path) -> Path:
    return repo_root / "data" / "mock" / "L3_out_scenario_decision.json"


@pytest.fixture(scope="session")
def mock_frames(mock_path: Path) -> list[Layer3_DecisionOutput]:
    return load_l3_frames(mock_path)


@pytest.fixture
def make_frame() -> Callable[..., Layer3_DecisionOutput]:
    def factory(
        frame_id: int,
        *,
        event: str = "none",
        priority: int = 3,
        mute: bool = False,
        audio: str = "none",
        timestamp: float | None = None,
        ttc: float = 5.0,
        weather: str = "clear",
        lighting: str = "day",
    ) -> Layer3_DecisionOutput:
        return Layer3_DecisionOutput.model_validate(
            {
                "frame_metadata": {
                    "frame_id": frame_id,
                    "timestamp": timestamp if timestamp is not None else frame_id / 30,
                },
                "decision_matrix": {
                    "active_event": event,
                    "priority_level": priority,
                    "actuation_signals": {
                        "audio": audio,
                        "visual": "none",
                        "mute_slm": mute,
                    },
                },
                "passthrough_context": {
                    "scene_understanding": {
                        "weather": weather,
                        "lighting": lighting,
                    },
                    "ttc_closest": ttc,
                },
            }
        )

    return factory
