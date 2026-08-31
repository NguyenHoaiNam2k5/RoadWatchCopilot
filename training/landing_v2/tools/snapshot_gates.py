"""Chụp trạng thái cổng chất lượng từ web_demo vào trong landing_v2.

Trang cần đối chiếu được với nguồn, nhưng thư mục này còn phải build trong
Docker (chỉ có chính nó trong context) và phải zip gửi người khác test. Vì vậy
số liệu được chụp thành một snapshot nằm cùng thư mục; test luôn đối chiếu
trang với snapshot, và chỉ đối chiếu snapshot với web_demo khi có repo.

    /usr/bin/python3.14 training/landing_v2/tools/snapshot_gates.py
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EVAL = ROOT / "web_demo" / "evaluation"
OUT = Path(__file__).resolve().parents[1] / "src" / "data" / "gates.json"

FILES = [
    "rw05_quality_gate_current.json",
    "rw06_quality_gate_v2.json",
    "rw07_calibration_gate.json",
    "rw10_lane_review_gate_v2.json",
    "rw11_quality_gate.json",
    "rw12_quality_gate.json",
]

KEEP = (
    "task_id", "status", "generated_at", "training_blocked",
    "maneuver_recall", "maneuver_ground_truth_events", "maneuver_matched_events",
    "direction_accuracy", "duplicate_event_rate", "false_critical_per_minute",
    "relative_event_recall", "false_events_per_minute", "measured_seconds",
    "metric_ttc_alerting_allowed", "permutations_evaluated",
    "unique_output_signatures", "human_gate",
)


def main() -> None:
    out = {"source": "web_demo/evaluation", "gates": {}}
    for name in FILES:
        path = EVAL / name
        raw = path.read_bytes()
        data = json.loads(raw)
        out["gates"][name] = {
            "sha256": hashlib.sha256(raw).hexdigest(),
            **{k: data[k] for k in KEEP if k in data},
        }
        print(f"{name:38s} {data.get('status')}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n-> {OUT.relative_to(Path.cwd()) if OUT.is_relative_to(Path.cwd()) else OUT}")


if __name__ == "__main__":
    main()
