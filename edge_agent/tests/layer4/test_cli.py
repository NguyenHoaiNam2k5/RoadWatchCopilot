"""Tests for the consolidated Layer 4 CLI."""

import json
from pathlib import Path

import pytest

from edge_agent.src.main import build_parser, main


@pytest.mark.parametrize("command", ["replay", "slm-smoke", "tts-smoke", "interrupt"])
def test_subcommand_help_exists(command: str) -> None:
    with pytest.raises(SystemExit) as exc_info:
        build_parser().parse_args([command, "--help"])

    assert exc_info.value.code == 0


def test_fake_replay_cli_runs_full_mock(
    mock_path: Path, tmp_path: Path, capsys
) -> None:
    exit_code = main(
        [
            "--log-level",
            "WARNING",
            "replay",
            "--mock",
            str(mock_path),
            "--no-realtime",
            "--backend",
            "fake",
            "--tts",
            "fake",
            "--output-dir",
            str(tmp_path),
        ]
    )

    assert exit_code == 0
    metrics = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert metrics["frames_received"] == 150
    assert metrics["alert_events"] == 1
    assert metrics["critical_transitions"] == 1
    assert metrics["slm_calls"] == 1
    assert metrics["tts_calls"] == 1


def test_replay_cli_reports_missing_piper_configuration(
    mock_path: Path, tmp_path: Path
) -> None:
    exit_code = main(
        [
            "replay",
            "--mock",
            str(mock_path),
            "--tts",
            "piper",
            "--output-dir",
            str(tmp_path),
        ]
    )

    assert exit_code == 2
