#!/usr/bin/env python3
"""Benchmark độc lập cho Qwen ONNX dùng đúng prompt và validator RoadWatch."""

from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "web_demo" / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from roadwatch.slm import (  # noqa: E402
    OrtCausalLM,
    SHOT_INPUTS,
    SHOT_OUTPUTS,
    SYSTEM_PROMPTS,
    _clean_output,
    compact_json,
    validate_output,
)


# These targets differ from the one-shot example but preserve the evidence
# schema consumed by the deployed prompt and validator.
CASE_OVERRIDES: dict[str, dict[str, Any]] = {
    "fcw": {"object": "xe tải", "track": 4, "bbox_pct": 24, "closing_rate_s": 0.40, "risk": 0.71},
    "lead_vehicle_braking": {"object": "xe buýt", "track": 11, "bbox_pct": 26, "closing_rate_s": 0.31, "brake_light": 0.53},
    "vulnerable_road_user": {"object": "người đi xe máy", "track": 21, "risk": 0.63},
    "cut_in": {"object": "xe tải", "track": 31, "position": "phía trước bên phải", "origin": "bên phải"},
    "cross_traffic": {"object": "người đi bộ", "track": 41, "direction": "từ trái sang phải"},
    "ldw": {"side": "trái", "lane_offset": 0.41},
    "speed_sign": {"value": 70, "confidence": 0.87},
    "traffic_sign": {"sign": "biển cấm đi vào", "label": "No entry", "confidence": 0.85},
}


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def payload_for(event_type: str) -> dict[str, Any]:
    payload = deepcopy(SHOT_INPUTS[event_type])
    payload.update(CASE_OVERRIDES[event_type])
    return payload


def prompt_for(event_type: str, payload: dict[str, Any]) -> str:
    messages = (
        ("system", SYSTEM_PROMPTS[event_type]),
        ("user", compact_json(SHOT_INPUTS[event_type])),
        ("assistant", SHOT_OUTPUTS[event_type]),
        ("user", compact_json(payload)),
    )
    return "".join(f"<|im_start|>{role}\n{content}<|im_end|>\n" for role, content in messages) + "<|im_start|>assistant\n"


def render_report(result: dict[str, Any]) -> str:
    lines = [
        "# RoadWatch SLM ONNX benchmark", "",
        "Benchmark độc lập: chỉ nạp `roadwatch.slm`; không chạy video, API, WebSocket hay pipeline RoadWatch.", "",
        "| Event | Runs | Valid | Quality | P50 full | P95 full | Mean tok/s |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for event, summary in result["summaries"].items():
        lines.append(
            f"| {event} | {summary['runs']} | {summary['valid_rate']:.1%} | {summary['quality_mean']:.1f} | "
            f"{summary['p50_ms']:.1f} ms | {summary['p95_ms']:.1f} ms | {summary['tokens_per_second']:.1f} |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", type=Path, default=REPO_ROOT / "web_demo" / "models" / "qwen2.5-0.5b")
    parser.add_argument("--device", choices=("cuda", "auto", "cpu", "directml"), default="cuda")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--max-new-tokens", type=int, default=128)
    parser.add_argument("--allow-non-cuda", action="store_true", help="Functional smoke tests only, never GPU evidence.")
    parser.add_argument("--report-dir", type=Path)
    args = parser.parse_args()
    if args.repeats < 1:
        raise SystemExit("--repeats phải >= 1")

    model = OrtCausalLM(args.model_dir, device=args.device)
    if not args.allow_non_cuda and model.provider != "CUDAExecutionProvider":
        raise SystemExit(f"CUDA benchmark yêu cầu CUDAExecutionProvider, hiện là {model.provider}")
    report_dir = args.report_dir or Path(__file__).parent / "reports" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, Any]] = []
    for event_type in SHOT_INPUTS:
        payload = payload_for(event_type)
        prompt = prompt_for(event_type, payload)
        model.generate(prompt, args.max_new_tokens)  # Warm-up is excluded.
        for repeat in range(args.repeats):
            generation = model.generate(prompt, args.max_new_tokens)
            valid, quality, failures = validate_output(payload, generation.output)
            rows.append({
                "event": event_type, "repeat": repeat, "input": payload,
                "output": _clean_output(generation.output), "valid": valid,
                "quality_score": quality, "failures": failures,
                "prompt_tokens": generation.prompt_tokens, "output_tokens": generation.output_tokens,
                "latency_ms": generation.latency_ms,
                "tokens_per_second": generation.output_tokens / (generation.latency_ms / 1000) if generation.latency_ms else 0.0,
            })

    summaries: dict[str, dict[str, float]] = {}
    for event_type in SHOT_INPUTS:
        samples = [row for row in rows if row["event"] == event_type]
        latencies = [float(row["latency_ms"]) for row in samples]
        summaries[event_type] = {
            "runs": float(len(samples)),
            "valid_rate": sum(bool(row["valid"]) for row in samples) / len(samples),
            "quality_mean": sum(float(row["quality_score"]) for row in samples) / len(samples),
            "p50_ms": percentile(latencies, 0.50), "p95_ms": percentile(latencies, 0.95),
            "tokens_per_second": sum(float(row["tokens_per_second"]) for row in samples) / len(samples),
        }
    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(), "model_dir": str(args.model_dir),
        "provider": model.provider, "load_ms": model.load_ms, "max_new_tokens": args.max_new_tokens,
        "repeats": args.repeats, "runs": rows, "summaries": summaries,
    }
    (report_dir / "benchmark_results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (report_dir / "TECHNICAL_REPORT_VI.md").write_text(render_report(result), encoding="utf-8")
    print(json.dumps({"report_dir": str(report_dir), "summaries": summaries}, ensure_ascii=False, indent=2))
    if any(not row["valid"] for row in rows):
        raise SystemExit("Có output không đạt validator; xem benchmark_results.json")


if __name__ == "__main__":
    main()
