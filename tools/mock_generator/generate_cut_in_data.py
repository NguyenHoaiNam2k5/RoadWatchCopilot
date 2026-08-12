"""Generate a deterministic Layer 1 scenario for ego-lane cut-in testing."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def generate_cut_in_scenario(
    num_frames: int = 40,
    fps: float = 30.0,
    start_timestamp: float = 1_700_000_000.0,
) -> list[dict]:
    """Move one car from left of the ego lane into it at frame 26."""
    if num_frames < 1:
        raise ValueError("num_frames must be positive")
    if fps <= 0.0:
        raise ValueError("fps must be positive")

    frames = []
    for index in range(num_frames):
        frame_id = index + 1
        center_x = 400.0 + 6.0 * index
        frames.append(
            {
                "frame_metadata": {
                    "frame_id": frame_id,
                    "timestamp": start_timestamp + index / fps,
                },
                "scene_understanding": {
                    "weather": "clear",
                    "lighting": "day",
                },
                "objects": [
                    {
                        "class_name": "car",
                        "confidence": 0.95,
                        "bbox": [center_x - 50.0, 380.0, center_x + 50.0, 450.0],
                        "depth_z": 30.0,
                    }
                ],
                "lanes": {
                    "left_lane": [
                        [500.0, 720.0],
                        [550.0, 450.0],
                        [600.0, 200.0],
                    ],
                    "right_lane": [
                        [780.0, 720.0],
                        [730.0, 450.0],
                        [680.0, 200.0],
                    ],
                },
            }
        )
    return frames


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Layer 1 cut-in mock data")
    parser.add_argument(
        "--output",
        default="data/mock/L1_out_scenario_cut_in.json",
    )
    parser.add_argument("--frames", type=int, default=40)
    args = parser.parse_args()

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frames = generate_cut_in_scenario(num_frames=args.frames)
    with output_path.open("w", encoding="utf-8") as output_file:
        json.dump(frames, output_file, ensure_ascii=False, indent=2)
    print(f"Generated {len(frames)} cut-in frames; output: {output_path}")


if __name__ == "__main__":
    main()
