"""Run one opt-in local SLM generation through the Layer 4 Output Guard."""

import argparse
import asyncio
import os
import sys
import time

from edge_agent.src.layer4.models import AlertEvent
from edge_agent.src.layer4.output_guard import guard_warning
from edge_agent.src.layer4.prompt_generator import generate_prompt
from edge_agent.src.layer4.slm_backend import (
    FakeSLMBackend,
    LlamaServerBackend,
    SLMError,
)
from edge_agent.src.layer4.templates import FALLBACK_WARNINGS

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


class _WordCounter:
    def count(self, text: str) -> int:
        return len(text.split())


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("fake", "llama_server"), default="fake")
    parser.add_argument(
        "--base-url",
        default=os.getenv("SLM_BASE_URL", "http://127.0.0.1:8080"),
    )
    parser.add_argument("--model", default=os.getenv("SLM_MODEL", "local"))
    parser.add_argument("--event", choices=("FCW", "LDW", "Cut-in"), default="FCW")
    parser.add_argument("--max-prompt-tokens", type=int, default=100)
    parser.add_argument("--timeout", type=float, default=15.0)
    return parser


async def _run(args: argparse.Namespace) -> int:
    now = time.monotonic()
    event = AlertEvent(
        source_frame_id=1,
        source_timestamp=time.time(),
        event_type=args.event,
        ttc_closest=2.0,
        weather="rainy",
        lighting="night",
        created_monotonic=now,
        expires_monotonic=now + 30.0,
    )
    prompt = generate_prompt(event, _WordCounter(), max_tokens=args.max_prompt_tokens)
    if args.backend == "fake":
        backend = FakeSLMBackend(FALLBACK_WARNINGS[args.event])
        rendered_token_count = None
    else:
        backend = LlamaServerBackend(
            args.base_url,
            model=args.model,
            timeout_seconds=args.timeout,
        )
        rendered_token_count = await backend.count_prompt_tokens(prompt)
        if rendered_token_count > args.max_prompt_tokens:
            raise RuntimeError(
                f"Rendered prompt has {rendered_token_count} model tokens; "
                f"limit is {args.max_prompt_tokens}"
            )

    raw = await backend.generate(prompt, asyncio.Event())
    decision = guard_warning(
        raw,
        event,
        muted=False,
        now_monotonic=time.monotonic(),
    )
    print(f"prompt={prompt}")
    if rendered_token_count is not None:
        print(f"rendered_prompt_tokens={rendered_token_count}")
    print(f"raw_output={raw}")
    print(f"guard={decision.model_dump_json()}")
    return 0 if decision.action in {"accept", "fallback"} else 1


def main() -> int:
    args = _parser().parse_args()
    try:
        return asyncio.run(_run(args))
    except (SLMError, RuntimeError, ValueError) as exc:
        print(f"SLM smoke failed: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
