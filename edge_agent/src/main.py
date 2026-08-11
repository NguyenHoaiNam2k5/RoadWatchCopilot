"""Command-line entrypoint for RoadWatch Edge Agent Layer 4."""

import argparse
import asyncio
import json
import logging
import os
import shlex
import sys
from pathlib import Path

from edge_agent.scripts import run_interrupt_demo, run_slm_smoke, run_tts_smoke
from edge_agent.src.layer4.audio_arbiter import (
    AudioArbiter,
    FakeAudioPlayer,
    SubprocessAudioPlayer,
)
from edge_agent.src.layer4.event_gate import EventGate
from edge_agent.src.layer4.frame_replay import load_l3_frames, replay_l3_frames
from edge_agent.src.layer4.orchestrator import Layer4Orchestrator
from edge_agent.src.layer4.slm_backend import FakeSLMBackend, LlamaServerBackend
from edge_agent.src.layer4.templates import FALLBACK_WARNINGS
from edge_agent.src.layer4.tts_backend import FakeTTSBackend, PiperTTSBackend

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MOCK_PATH = REPO_ROOT / "data" / "mock" / "L3_out_scenario_decision.json"


class WordTokenCounter:
    """Unit/demo counter; real tokenizer verification remains in SLM smoke."""

    def count(self, text: str) -> int:
        return len(text.split())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--log-level",
        choices=("DEBUG", "INFO", "WARNING", "ERROR"),
        default="INFO",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    replay = subparsers.add_parser("replay", help="Replay an L3 mock through Layer 4")
    replay.add_argument("--mock", type=Path, default=DEFAULT_MOCK_PATH)
    replay.add_argument(
        "--realtime", action=argparse.BooleanOptionalAction, default=False
    )
    replay.add_argument("--fps", type=float, default=30.0)
    replay.add_argument(
        "--backend", choices=("fake", "llama_server"), default="fake"
    )
    replay.add_argument(
        "--slm-base-url",
        default=os.getenv("SLM_BASE_URL", "http://127.0.0.1:8080"),
    )
    replay.add_argument("--slm-model", default=os.getenv("SLM_MODEL", "local"))
    replay.add_argument("--slm-timeout", type=float, default=15.0)
    replay.add_argument("--tts", choices=("fake", "piper"), default="fake")
    replay.add_argument("--piper-bin", type=Path)
    replay.add_argument("--piper-model", type=Path)
    replay.add_argument("--piper-config", type=Path)
    replay.add_argument("--tts-timeout", type=float, default=30.0)
    replay.add_argument(
        "--output-dir", type=Path, default=Path("edge_agent/artifacts/layer4")
    )
    replay.add_argument("--urgent-wav", type=Path)
    replay.add_argument(
        "--audio-player-command",
        help='Shell-free command parsed into args; use "{path}" for the WAV',
    )

    slm_smoke = subparsers.add_parser(
        "slm-smoke", help="Run fake or local llama-server smoke"
    )
    slm_smoke.add_argument(
        "--backend", choices=("fake", "llama_server"), default="fake"
    )
    slm_smoke.add_argument(
        "--base-url", default=os.getenv("SLM_BASE_URL", "http://127.0.0.1:8080")
    )
    slm_smoke.add_argument("--model", default=os.getenv("SLM_MODEL", "local"))
    slm_smoke.add_argument(
        "--event", choices=("FCW", "LDW", "Cut-in"), default="FCW"
    )
    slm_smoke.add_argument("--max-prompt-tokens", type=int, default=100)
    slm_smoke.add_argument("--timeout", type=float, default=15.0)

    tts_smoke = subparsers.add_parser(
        "tts-smoke", help="Generate golden warning WAV files"
    )
    tts_smoke.add_argument("--backend", choices=("fake", "piper"), default="fake")
    tts_smoke.add_argument(
        "--output-dir", type=Path, default=Path("edge_agent/artifacts/layer4")
    )
    tts_smoke.add_argument("--piper-bin", type=Path)
    tts_smoke.add_argument("--piper-model", type=Path)
    tts_smoke.add_argument("--piper-config", type=Path)
    tts_smoke.add_argument("--timeout", type=float, default=30.0)

    interrupt = subparsers.add_parser(
        "interrupt", help="Play a WAV and interrupt it after a delay"
    )
    interrupt.add_argument("--wav", type=Path, required=True)
    interrupt.add_argument("--interrupt-after", type=float, default=2.0)
    interrupt.add_argument(
        "--player-command", nargs=argparse.REMAINDER, required=True
    )
    return parser


async def run_replay(args: argparse.Namespace) -> int:
    frames = load_l3_frames(args.mock)
    if args.backend == "llama_server":
        slm_backend = LlamaServerBackend(
            args.slm_base_url,
            model=args.slm_model,
            timeout_seconds=args.slm_timeout,
        )
    else:
        slm_backend = FakeSLMBackend(FALLBACK_WARNINGS["FCW"])

    if args.tts == "piper":
        if args.piper_bin is None or args.piper_model is None:
            raise ValueError("Piper requires --piper-bin and --piper-model")
        tts_backend = PiperTTSBackend(
            args.piper_bin,
            args.piper_model,
            model_config_path=args.piper_config,
            timeout_seconds=args.tts_timeout,
        )
    else:
        tts_backend = FakeTTSBackend()

    if args.audio_player_command:
        player = SubprocessAudioPlayer(shlex.split(args.audio_player_command))
    else:
        player = FakeAudioPlayer(block=False)
    audio_arbiter = AudioArbiter(player)
    orchestrator = Layer4Orchestrator(
        event_gate=EventGate(),
        token_counter=WordTokenCounter(),
        slm_backend=slm_backend,
        tts_backend=tts_backend,
        audio_arbiter=audio_arbiter,
        output_dir=args.output_dir,
        urgent_wav_path=args.urgent_wav,
    )

    try:
        await replay_l3_frames(
            frames,
            orchestrator.on_l3_frame,
            realtime=args.realtime,
            fps=args.fps,
        )
        await orchestrator.drain()
        await audio_arbiter.wait_idle()
        print(json.dumps(orchestrator.metrics.to_dict(), ensure_ascii=False))
        return 0
    finally:
        await orchestrator.shutdown()


async def _dispatch(args: argparse.Namespace) -> int:
    if args.command == "replay":
        return await run_replay(args)
    if args.command == "slm-smoke":
        return await run_slm_smoke._run(args)
    if args.command == "tts-smoke":
        return await run_tts_smoke._run(args)
    if args.command == "interrupt":
        return await run_interrupt_demo._run(args)
    raise ValueError(f"Unsupported command: {args.command}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=getattr(logging, args.log_level))
    try:
        return asyncio.run(_dispatch(args))
    except (OSError, RuntimeError, ValueError) as exc:
        logging.getLogger(__name__).error("Layer 4 command failed: %s", exc)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
