"""In-memory orchestrator for the complete Layer 2 kinematics pipeline."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

from edge_agent.src.Layer2.collision_risk_estimator import estimate_risk_frames
from edge_agent.src.Layer2.cut_in_detector import detect_cut_in_frames
from edge_agent.src.Layer2.iou_tracker import track_frames
from edge_agent.src.Layer2.momentum_calculator import calculate_momentum_frames


@dataclass(frozen=True, slots=True)
class Layer2PipelineConfig:
    """Configuration shared by all stages of one Layer 2 run."""

    iou_threshold: float = 0.5
    high_confidence_threshold: float = 0.6
    low_confidence_threshold: float = 0.1
    new_track_threshold: float | None = None
    max_age: int = 30
    depth_measurement_std: float = 0.5
    depth_acceleration_std: float = 2.0
    tlc_warning_seconds: float = 1.5
    lateral_velocity_smoothing: float = 0.3
    max_abs_lateral_velocity: float = 2_000.0
    acceleration_smoothing: float = 0.2
    max_abs_acceleration: float = 20.0
    emit_collision_warnings: bool = True


def run_layer2_frames(
    frames: Sequence[Mapping[str, Any]],
    config: Layer2PipelineConfig | None = None,
) -> list[dict[str, Any]]:
    """Run Tracking, Momentum, Cut-in, and Risk without intermediate files."""
    if isinstance(frames, (str, bytes)) or not isinstance(frames, Sequence):
        raise ValueError("frames must be a sequence")
    pipeline_config = config or Layer2PipelineConfig()

    tracked_frames = track_frames(
        frames,
        iou_threshold=pipeline_config.iou_threshold,
        high_confidence_threshold=pipeline_config.high_confidence_threshold,
        low_confidence_threshold=pipeline_config.low_confidence_threshold,
        new_track_threshold=pipeline_config.new_track_threshold,
        max_age=pipeline_config.max_age,
    )
    momentum_frames = calculate_momentum_frames(
        tracked_frames,
        measurement_std=pipeline_config.depth_measurement_std,
        acceleration_std=pipeline_config.depth_acceleration_std,
    )
    cut_in_frames = detect_cut_in_frames(
        momentum_frames,
        tlc_warning_seconds=pipeline_config.tlc_warning_seconds,
        lateral_velocity_smoothing=pipeline_config.lateral_velocity_smoothing,
        max_abs_lateral_velocity=pipeline_config.max_abs_lateral_velocity,
    )
    return estimate_risk_frames(
        cut_in_frames,
        emit_warnings=pipeline_config.emit_collision_warnings,
        acceleration_smoothing=pipeline_config.acceleration_smoothing,
        max_abs_acceleration=pipeline_config.max_abs_acceleration,
    )


def run_layer2_json_file(
    input_path: str | Path,
    output_path: str | Path,
    config: Layer2PipelineConfig | None = None,
) -> list[dict[str, Any]]:
    """Read one L1 JSON file and write only the final Pydantic-valid L2 JSON."""
    source_path = Path(input_path)
    with source_path.open(encoding="utf-8") as source_file:
        frames = json.load(source_file)
    if not isinstance(frames, list):
        raise ValueError("input JSON must contain a list of frames")

    output_frames = run_layer2_frames(frames, config=config)
    destination_path = Path(output_path)
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    with destination_path.open("w", encoding="utf-8") as destination_file:
        json.dump(output_frames, destination_file, ensure_ascii=False, indent=2)
    return output_frames


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the complete Layer 2 pipeline and write one final JSON"
    )
    parser.add_argument(
        "--input",
        default="data/mock/L1_out_scenario_approaching_car.json",
        help="Raw Layer 1 JSON array",
    )
    parser.add_argument(
        "--output",
        default="data/mock/L2_out_scenario_approaching_car.json",
        help="Final Layer 2 JSON output",
    )

    tracker_group = parser.add_argument_group("Object Tracking")
    tracker_group.add_argument("--iou-threshold", type=float, default=0.5)
    tracker_group.add_argument(
        "--high-confidence-threshold", type=float, default=0.6
    )
    tracker_group.add_argument(
        "--low-confidence-threshold", type=float, default=0.1
    )
    tracker_group.add_argument("--new-track-threshold", type=float)
    tracker_group.add_argument("--max-age", type=int, default=30)

    momentum_group = parser.add_argument_group("Momentum Calculator")
    momentum_group.add_argument("--depth-measurement-std", type=float, default=0.5)
    momentum_group.add_argument("--depth-acceleration-std", type=float, default=2.0)

    cut_in_group = parser.add_argument_group("Cut-in Detector")
    cut_in_group.add_argument("--tlc-warning-seconds", type=float, default=1.5)
    cut_in_group.add_argument(
        "--lateral-velocity-smoothing", type=float, default=0.3
    )
    cut_in_group.add_argument(
        "--max-abs-lateral-velocity", type=float, default=2_000.0
    )

    risk_group = parser.add_argument_group("Collision Risk Estimator")
    risk_group.add_argument("--acceleration-smoothing", type=float, default=0.2)
    risk_group.add_argument("--max-abs-acceleration", type=float, default=20.0)
    risk_group.add_argument(
        "--quiet",
        action="store_true",
        help="Do not print per-frame collision warnings",
    )
    args = parser.parse_args()

    config = Layer2PipelineConfig(
        iou_threshold=args.iou_threshold,
        high_confidence_threshold=args.high_confidence_threshold,
        low_confidence_threshold=args.low_confidence_threshold,
        new_track_threshold=args.new_track_threshold,
        max_age=args.max_age,
        depth_measurement_std=args.depth_measurement_std,
        depth_acceleration_std=args.depth_acceleration_std,
        tlc_warning_seconds=args.tlc_warning_seconds,
        lateral_velocity_smoothing=args.lateral_velocity_smoothing,
        max_abs_lateral_velocity=args.max_abs_lateral_velocity,
        acceleration_smoothing=args.acceleration_smoothing,
        max_abs_acceleration=args.max_abs_acceleration,
        emit_collision_warnings=not args.quiet,
    )
    output_frames = run_layer2_json_file(args.input, args.output, config=config)
    track_ids = sorted(
        {
            tracked_object["track_id"]
            for frame in output_frames
            for tracked_object in frame["tracked_objects"]
        }
    )
    hazard_counts = Counter(
        tracked_object["kinematics"]["hazard_level"]
        for frame in output_frames
        for tracked_object in frame["tracked_objects"]
    )
    cut_in_frames = sum(
        any(obj["kinematics"]["is_cut_in"] for obj in frame["tracked_objects"])
        for frame in output_frames
    )
    print(
        f"Layer 2 complete: frames={len(output_frames)}, tracks={track_ids}, "
        f"hazards={dict(hazard_counts)}, cut-in frames={cut_in_frames}, "
        f"output={args.output}"
    )


if __name__ == "__main__":
    main()
