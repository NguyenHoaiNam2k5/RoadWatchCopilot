"""Play a long WAV and interrupt Layer 4 voice after a configured delay."""

import argparse
import asyncio
import sys
from pathlib import Path

from edge_agent.src.layer4.audio_arbiter import (
    AudioArbiter,
    AudioPlayerError,
    SubprocessAudioPlayer,
)
from edge_agent.src.layer4.tts_backend import validate_wav

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wav", type=Path, required=True)
    parser.add_argument("--interrupt-after", type=float, default=2.0)
    parser.add_argument(
        "--player-command",
        nargs=argparse.REMAINDER,
        required=True,
        help="Command argument list; use {path} for the WAV path",
    )
    return parser


async def _run(args: argparse.Namespace) -> int:
    if args.interrupt_after < 0:
        raise ValueError("--interrupt-after cannot be negative")
    validate_wav(args.wav)
    player = SubprocessAudioPlayer(args.player_command)
    arbiter = AudioArbiter(player)
    try:
        accepted = await arbiter.play_voice(args.wav, "manual-interrupt-demo")
        if not accepted:
            raise RuntimeError("Audio Arbiter rejected the demo voice")
        print(f"Playing {args.wav}; interrupting after {args.interrupt_after:g}s")
        await asyncio.sleep(args.interrupt_after)
        await arbiter.mute_voice()
        print("Voice stopped and pending queue purged; old audio will not resume.")
        await arbiter.unmute_voice()
        return 0
    finally:
        await arbiter.shutdown()


def main() -> int:
    args = _parser().parse_args()
    try:
        return asyncio.run(_run(args))
    except (AudioPlayerError, OSError, RuntimeError, ValueError) as exc:
        print(f"Interrupt demo failed: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
