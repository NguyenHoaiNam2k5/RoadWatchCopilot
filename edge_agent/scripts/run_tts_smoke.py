"""Generate golden Layer 4 warning WAV files with fake or local Piper TTS."""

import argparse
import asyncio
import os
import sys
from pathlib import Path

from edge_agent.src.layer4.tts_backend import (
    FakeTTSBackend,
    PiperTTSBackend,
    TTSError,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

GOLDEN_PHRASES = (
    "Chú ý nguy cơ va chạm phía trước.",
    "Chú ý xe đang lệch làn.",
    "Chú ý phương tiện đang nhập làn.",
    "Trời mưa, hãy chú ý khoảng cách phía trước.",
    "Giới hạn tốc độ bốn mươi.",
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("fake", "piper"), default="fake")
    parser.add_argument(
        "--output-dir", type=Path, default=Path("edge_agent/artifacts/layer4")
    )
    parser.add_argument(
        "--piper-bin",
        type=Path,
        default=Path(os.environ["PIPER_BIN_PATH"])
        if os.getenv("PIPER_BIN_PATH")
        else None,
    )
    parser.add_argument(
        "--piper-model",
        type=Path,
        default=Path(os.environ["PIPER_MODEL_PATH"])
        if os.getenv("PIPER_MODEL_PATH")
        else None,
    )
    parser.add_argument(
        "--piper-config",
        type=Path,
        default=Path(os.environ["PIPER_MODEL_CONFIG_PATH"])
        if os.getenv("PIPER_MODEL_CONFIG_PATH")
        else None,
    )
    parser.add_argument("--timeout", type=float, default=30.0)
    return parser


async def _run(args: argparse.Namespace) -> int:
    if args.backend == "piper":
        if args.piper_bin is None or args.piper_model is None:
            raise ValueError(
                "Piper requires --piper-bin and --piper-model (or matching env vars)"
            )
        backend = PiperTTSBackend(
            args.piper_bin,
            args.piper_model,
            model_config_path=args.piper_config,
            timeout_seconds=args.timeout,
        )
    else:
        backend = FakeTTSBackend()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    for index, phrase in enumerate(GOLDEN_PHRASES, start=1):
        output = args.output_dir / f"golden-{index}.wav"
        result = await backend.synthesize(phrase, output)
        print(f"{phrase} -> {result}")
    return 0


def main() -> int:
    args = _parser().parse_args()
    try:
        return asyncio.run(_run(args))
    except (TTSError, OSError, ValueError) as exc:
        print(f"TTS smoke failed: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
