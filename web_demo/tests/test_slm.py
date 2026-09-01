from __future__ import annotations

import time
from pathlib import Path

from roadwatch.config import ConfigManager
from roadwatch.slm import (
    SHOT_OUTPUTS,
    SlmExplanationWorker,
    build_chat,
    build_payload,
    validate_output,
)
from roadwatch.storage import Storage


def _config() -> dict:
    return {
        "risk": {
            "fcw_warning": 0.56,
            "fcw_critical": 0.78,
            "fcw_width_ratio_min": 0.18,
            "fcw_relative_rate_min": 0.20,
            "hazard_confirmation_frames": 3,
            "emergency_width_ratio_min": 0.26,
            "emergency_bbox_area_ratio_min": 0.10,
            "trajectory_confirmation_frames": 1,
        },
        "slm": {
            "enabled": False,
            "model_dir": "qwen2.5-0.5b",
            "max_new_tokens": 96,
            "queue_size": 8,
        },
    }


def _fcw_event() -> dict:
    return {
        "event_type": "fcw",
        "severity": "warning",
        "message": "Cảnh báo xe phía trước.",
        "confidence": 0.88,
        "risk_score": 0.73,
        "object_id": 4,
        "location": "phía trước",
        "event_id": "fcw-test-1",
        "evidence": {
            "object_label": "truck",
            "path_conflict": True,
            "box_width_ratio": 0.24,
            "relative_closing_rate_per_s": 0.40,
            "confirmation_frames_required": 3,
        },
    }


def test_fcw_payload_uses_rule_evidence_and_omits_internal_fields() -> None:
    payload = build_payload(_fcw_event(), _config())
    assert payload == {
        "event": "fcw",
        "level": "warning",
        "object": "xe tải",
        "track": 4,
        "position": "phía trước",
        "conflict": True,
        "bbox_pct": 24,
        "bbox_min_pct": 18,
        "closing_rate_s": 0.4,
        "closing_min_s": 0.2,
        "risk": 0.73,
        "risk_min": 0.56,
        "frames": 3,
    }
    prompt, current = build_chat(_fcw_event(), _config())
    assert current == payload
    assert "image_space" not in prompt
    assert "trigger_path" not in prompt


def test_validator_accepts_grounded_one_sentence_and_rejects_bad_output() -> None:
    payload = build_payload(_fcw_event(), _config())
    good = (
        "FCW warning được kích hoạt cho xe tải thuộc track 4 ở phía trước vì đối tượng "
        "xung đột với quỹ đạo dự kiến, bounding box chiếm 24% chiều rộng frame vượt ngưỡng "
        "18%, mức tiếp cận tương đối đạt 0,40/s vượt ngưỡng 0,20/s, risk score đạt 0,73 "
        "vượt ngưỡng 0,56 và điều kiện được duy trì trong 3 frame xác nhận."
    )
    valid, score, failed = validate_output(payload, good)
    assert valid
    assert score >= 90
    assert not failed

    invalid, _, failed = validate_output(
        payload,
        "FCW do path_conflict, TTC 0.75 giây; hãy phanh ngay.",
    )
    assert not invalid
    assert {"no_raw_keys", "no_hallucinated_physics", "no_action_advice"} <= set(failed)


def test_variant_shots_only_require_evidence_present_in_payload() -> None:
    variants = (
        (
                {
                    **_fcw_event(),
                    "severity": "critical",
                    "confidence": 0.68,
                    "risk_score": 0.83,
                    "object_id": 128,
                    "location": "phía trước",
                    "evidence": {
                        **_fcw_event()["evidence"],
                        "path_conflict": False,
                    "box_width_ratio": 0.31,
                    "bbox_area_ratio": 0.17,
                    "emergency_near_field": True,
                    "confirmation_frames_required": 2,
                },
            },
            "fcw_emergency",
        ),
        (
            {
                "event_type": "cut_in",
                "severity": "warning",
                "object_id": 128,
                "location": "phía trước bên phải",
                "evidence": {
                    "object_label": "car",
                    "path_conflict": True,
                    "origin_side": "right",
                    "trajectory_lateral": 0.08,
                    "vehicle_merge_override": True,
                },
            },
            "cut_in_merge_override",
        ),
        (
            {
                "event_type": "lead_vehicle_braking",
                "severity": "warning",
                "object_id": 128,
                "location": "phía trước",
                "evidence": {
                    "object_label": "car",
                    "path_conflict": True,
                    "box_width_ratio": 0.14,
                    "paired_brake_lamp_cue": True,
                    "brake_light_score": 0.58,
                    "confirmation_frames": 3,
                },
            },
            "lead_vehicle_braking_brake_lamp",
        ),
    )
    for event, shot_key in variants:
        prompt, payload = build_chat(event, _config())
        valid, _, failed = validate_output(payload, SHOT_OUTPUTS[shot_key])
        assert valid, failed
        assert SHOT_OUTPUTS[shot_key] in prompt
        if shot_key == "fcw_emergency":
            assert "proximity_min" not in payload
        if shot_key == "cut_in_merge_override":
            assert "approach_min" not in payload


def test_cut_in_override_omits_unmet_numeric_gates() -> None:
    event = {
        "event_type": "cut_in",
        "severity": "warning",
        "risk_score": 0.36,
        "object_id": 7,
        "location": "phía trước bên phải",
        "evidence": {
            "object_label": "car",
            "path_conflict": True,
            "origin_side": "right",
            "trajectory_lateral": 0.0235,
            "approaching_score": 0.0235,
            "risk_gate": False,
            "vehicle_merge_override": True,
            "proximity_override": False,
        },
    }
    prompt, payload = build_chat(event, _config())
    assert payload["gate"] == "merge_or_proximity_override"
    assert "risk" not in payload
    assert "risk_min" not in payload
    assert "approach" not in payload
    assert "approach_min" not in payload
    assert SHOT_OUTPUTS["cut_in_merge_override"] in prompt


def test_storage_persists_async_slm_lifecycle(tmp_path: Path) -> None:
    storage = Storage(tmp_path / "events.db")
    event = {
        **_fcw_event(),
        "created_at": time.time(),
        "audio_action": "hud",
    }
    storage.add_event(event)
    storage.update_event_slm(
        "fcw-test-1", "ready", "Giải thích hợp lệ.", 123.4, None
    )
    saved = storage.get_event_by_uuid("fcw-test-1")
    assert saved is not None
    assert saved["slm_status"] == "ready"
    assert saved["slm_explanation"] == "Giải thích hợp lệ."
    assert saved["slm_latency_ms"] == 123.4
    storage.close()


def test_disabled_worker_is_non_blocking() -> None:
    results: list[tuple[str, object]] = []
    worker = SlmExplanationWorker(_config(), lambda event_id, result: results.append((event_id, result)))
    assert worker.status()["state"] == "disabled"
    assert worker.submit(_fcw_event()) == "disabled"
    assert results == []
    worker.close()


def test_speed_classifier_onnx_can_be_selected_by_deployment_env(monkeypatch) -> None:
    monkeypatch.setenv("ROADWATCH_SPEED_CLASSIFIER_MODEL", "roadwatch_speed_digits_v2.onnx")
    config = ConfigManager().snapshot()
    assert config["inference"]["speed_classifier_model"] == "roadwatch_speed_digits_v2.onnx"
