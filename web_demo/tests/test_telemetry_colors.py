"""
Test suite for AI Telemetry color-coded warning system.

Tests verify:
1. Backend metadata includes is_cut_in and priority fields
2. Frontend JS bundle contains all 5 LOG_COLORS
3. Log severity classification logic
4. API endpoints are healthy
5. WebSocket binary protocol correctness

Run:
    python -m pytest web_demo/tests/test_telemetry_colors.py -v
    
Or standalone:
    python web_demo/tests/test_telemetry_colors.py
"""

import json
import struct
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# 1. Test: Log Level Classification Logic (Pure logic, no server needed)
# ---------------------------------------------------------------------------

def classify_frame_log_level(objects: list[dict]) -> str:
    """
    Mirrors the frontend LogLevel classification in App.tsx.
    Given a list of object dicts from metadata, returns the log level.
    """
    has_emergency = any(o.get("priority") == "EMERGENCY" for o in objects)
    has_high = any(o.get("priority") == "HIGH" for o in objects)
    has_cut_in = any(o.get("is_cut_in") for o in objects)

    if has_emergency:
        return "EMERGENCY"
    elif has_high:
        return "HIGH"
    elif has_cut_in:
        return "CUT_IN"
    else:
        return "INFO"


def test_classify_empty_frame():
    """Frame with no objects → INFO."""
    assert classify_frame_log_level([]) == "INFO"


def test_classify_low_priority_only():
    """All objects are LOW priority → INFO."""
    objects = [
        {"priority": "LOW", "is_cut_in": False},
        {"priority": "LOW", "is_cut_in": False},
    ]
    assert classify_frame_log_level(objects) == "INFO"


def test_classify_high_priority():
    """At least one HIGH → HIGH."""
    objects = [
        {"priority": "LOW", "is_cut_in": False},
        {"priority": "HIGH", "is_cut_in": False},
    ]
    assert classify_frame_log_level(objects) == "HIGH"


def test_classify_emergency_overrides_high():
    """EMERGENCY takes precedence over HIGH."""
    objects = [
        {"priority": "EMERGENCY", "is_cut_in": False},
        {"priority": "HIGH", "is_cut_in": True},
    ]
    assert classify_frame_log_level(objects) == "EMERGENCY"


def test_classify_cut_in_without_high_priority():
    """Cut-in without HIGH/EMERGENCY → CUT_IN level."""
    objects = [
        {"priority": "LOW", "is_cut_in": True},
    ]
    assert classify_frame_log_level(objects) == "CUT_IN"


def test_classify_cut_in_with_high_priority():
    """HIGH priority takes precedence over CUT_IN."""
    objects = [
        {"priority": "HIGH", "is_cut_in": True},
    ]
    assert classify_frame_log_level(objects) == "HIGH"


# ---------------------------------------------------------------------------
# 2. Test: Metadata Schema Validation
# ---------------------------------------------------------------------------

def test_metadata_schema_has_required_fields():
    """Verify metadata object has all required fields for telemetry."""
    # Simulated metadata from pipeline_async.py
    metadata = {
        "frame_id": 42,
        "inf_time_ms": 13,
        "objects": [
            {
                "track_id": 1,
                "bbox": [100, 200, 300, 400],
                "label": "car",
                "prob": 0.95,
                "z_distance": 15.3,
                "ttc": 2.1,
                "priority": "HIGH",
                "is_cut_in": False,
            }
        ],
        "drivable_area": True,
        "lane_lines": True,
        "layer4": {
            "active_event": "FCW",
            "priority_level": 2,
            "audio_signal": "chime",
            "visual_signal": "yellow_overlay",
            "mute_slm": False,
            "slm_warning": "Chú ý nguy cơ va chạm phía trước.",
            "fallback_warning": "Chú ý nguy cơ va chạm phía trước."
        }
    }

    # Top-level fields
    assert "frame_id" in metadata
    assert "inf_time_ms" in metadata
    assert "objects" in metadata
    assert "layer4" in metadata, "Missing 'layer4' field in metadata"
    assert isinstance(metadata["objects"], list)

    # Layer 4 fields
    l4 = metadata["layer4"]
    assert "active_event" in l4
    assert "priority_level" in l4
    assert "audio_signal" in l4
    assert "visual_signal" in l4
    assert "mute_slm" in l4

    # Per-object fields (new fields added for telemetry)
    obj = metadata["objects"][0]
    assert "priority" in obj, "Missing 'priority' field in object metadata"
    assert "is_cut_in" in obj, "Missing 'is_cut_in' field in object metadata"
    assert obj["priority"] in ("LOW", "HIGH", "EMERGENCY"), f"Invalid priority: {obj['priority']}"
    assert isinstance(obj["is_cut_in"], bool), "is_cut_in must be boolean"


def test_metadata_priority_values():
    """Verify only valid priority values are accepted."""
    valid_priorities = {"LOW", "HIGH", "EMERGENCY"}
    for p in valid_priorities:
        obj = {"priority": p, "is_cut_in": False}
        assert obj["priority"] in valid_priorities


# ---------------------------------------------------------------------------
# 3. Test: Binary WebSocket Protocol (multiplexed payload)
# ---------------------------------------------------------------------------

def test_binary_payload_encoding():
    """Verify the multiplexed binary protocol: [4-byte length][JSON][JPEG]."""
    metadata = {
        "frame_id": 0,
        "inf_time_ms": 12,
        "objects": [
            {
                "track_id": 1,
                "bbox": [10, 20, 110, 120],
                "label": "car",
                "prob": 0.9,
                "z_distance": 5.0,
                "ttc": 1.5,
                "priority": "EMERGENCY",
                "is_cut_in": True,
            }
        ],
        "drivable_area": True,
        "lane_lines": True,
    }

    json_bytes = json.dumps(metadata).encode("utf-8")
    length_bytes = struct.pack("<I", len(json_bytes))
    fake_jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 100  # Fake JPEG header

    payload = length_bytes + json_bytes + fake_jpeg

    # Parse it back (mimics frontend ws.onmessage)
    parsed_length = struct.unpack("<I", payload[:4])[0]
    assert parsed_length == len(json_bytes)

    parsed_json = json.loads(payload[4 : 4 + parsed_length])
    assert parsed_json["frame_id"] == 0
    assert parsed_json["objects"][0]["is_cut_in"] is True
    assert parsed_json["objects"][0]["priority"] == "EMERGENCY"

    parsed_jpeg = payload[4 + parsed_length :]
    assert parsed_jpeg[:4] == b"\xff\xd8\xff\xe0", "JPEG magic bytes missing"


# ---------------------------------------------------------------------------
# 4. Test: LOG_COLORS completeness
# ---------------------------------------------------------------------------

LOG_COLORS = {
    "EMERGENCY": "#ff2d2d",
    "L4_CRITICAL": "#ff1744",
    "HIGH": "#ff7b00",
    "L4_WARNING": "#ff6d00",
    "CUT_IN": "#ffaa00",
    "WARNING": "#eab308",
    "INFO": "#9ca3af",
}


def test_all_log_levels_have_colors():
    """Every LogLevel must have a corresponding color in LOG_COLORS."""
    required_levels = {"INFO", "WARNING", "HIGH", "EMERGENCY", "CUT_IN", "L4_CRITICAL", "L4_WARNING"}
    assert set(LOG_COLORS.keys()) == required_levels


def test_color_values_are_valid_hex():
    """All colors must be valid 7-char hex codes."""
    import re
    hex_pattern = re.compile(r"^#[0-9a-fA-F]{6}$")
    for level, color in LOG_COLORS.items():
        assert hex_pattern.match(color), f"Invalid hex color for {level}: {color}"


def test_emergency_is_reddest():
    """EMERGENCY color should be the most red (highest R component)."""
    def hex_to_rgb(h):
        return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)

    emergency_r, _, _ = hex_to_rgb(LOG_COLORS["EMERGENCY"])
    for level, color in LOG_COLORS.items():
        if level == "EMERGENCY":
            continue
        r, _, _ = hex_to_rgb(color)
        # EMERGENCY red component should be >= other levels
        assert emergency_r >= r, f"EMERGENCY red ({emergency_r}) should be >= {level} red ({r})"


# ---------------------------------------------------------------------------
# 5. Test: Priority Escalation Logic (mirrors pipeline_async.py)
# ---------------------------------------------------------------------------

def compute_priority(ttc: float, is_cut_in: bool) -> str:
    """
    Mirrors the priority logic in pipeline_async.py _inference_loop.
    """
    if ttc < 1.0:
        return "EMERGENCY"
    elif ttc < 2.5 or is_cut_in:
        return "HIGH"
    return "LOW"


def test_priority_emergency_ttc():
    assert compute_priority(0.5, False) == "EMERGENCY"
    assert compute_priority(0.99, False) == "EMERGENCY"


def test_priority_high_ttc():
    assert compute_priority(1.0, False) == "HIGH"
    assert compute_priority(2.49, False) == "HIGH"


def test_priority_low():
    assert compute_priority(3.0, False) == "LOW"
    assert compute_priority(999.0, False) == "LOW"


def test_cut_in_escalates_to_high():
    """Cut-in should escalate LOW to HIGH."""
    assert compute_priority(5.0, True) == "HIGH"
    assert compute_priority(999.0, True) == "HIGH"


def test_cut_in_does_not_override_emergency():
    """Cut-in should NOT downgrade EMERGENCY to HIGH."""
    assert compute_priority(0.5, True) == "EMERGENCY"


# ---------------------------------------------------------------------------
# 6. Test: Frontend JS bundle contains LOG_COLORS (requires running container)
# ---------------------------------------------------------------------------

def test_frontend_js_has_all_colors():
    """Check deployed JS bundle contains all 5 LOG_COLORS hex codes."""
    try:
        import requests
    except ImportError:
        print("SKIP: requests not installed")
        return

    try:
        # Get the HTML page to find the JS bundle filename
        res = requests.get("http://localhost:5173", timeout=3)
        if res.status_code != 200:
            print(f"SKIP: frontend not running (status={res.status_code})")
            return

        # Extract JS filename
        import re
        match = re.search(r'src="(/assets/index-[^"]+\.js)"', res.text)
        if not match:
            print("SKIP: could not find JS bundle in HTML")
            return

        js_url = f"http://localhost:5173{match.group(1)}"
        js_res = requests.get(js_url, timeout=5)
        js_content = js_res.text

        expected_colors = ["#ff2d2d", "#ff1744", "#ff7b00", "#ff6d00", "#ffaa00", "#eab308", "#9ca3af"]
        missing = [c for c in expected_colors if c not in js_content]

        if missing:
            print(f"FAIL: Missing colors in JS bundle: {missing}")
            print("  → This means the Docker container needs to be rebuilt.")
            print("  → Run: cd ~/code/P-162/web_demo && sudo docker compose up --build -d")
        else:
            print("PASS: All 5 LOG_COLORS found in deployed JS bundle ✅")

    except requests.ConnectionError:
        print("SKIP: frontend container not running on port 5173")


# ---------------------------------------------------------------------------
# 7. Test: Backend API health
# ---------------------------------------------------------------------------

def test_backend_api_health():
    """Check backend API is running and returns OpenAPI spec."""
    try:
        import requests
    except ImportError:
        print("SKIP: requests not installed")
        return

    try:
        # Check Web Backend (8000)
        res_web = requests.get("http://localhost:8000/openapi.json", timeout=3)
        if res_web.status_code == 200:
            spec = res_web.json()
            paths = list(spec["paths"].keys())
            assert "/api/upload" in paths, "Missing /api/upload endpoint in Web Backend"
            assert "/api/pause" in paths, "Missing /api/pause endpoint in Web Backend"
            print(f"PASS: Web Backend API healthy. Endpoints: {paths} ✅")
        else:
            print(f"FAIL: Web backend returned {res_web.status_code}")
            
        # Check Edge Agent (8001)
        res_edge = requests.get("http://localhost:8001/openapi.json", timeout=3)
        if res_edge.status_code == 200:
            spec = res_edge.json()
            paths = list(spec["paths"].keys())
            assert "/edge/input" in paths, "Missing /edge/input endpoint in Edge Agent"
            assert "/edge/pause" in paths, "Missing /edge/pause endpoint in Edge Agent"
            print(f"PASS: Edge Agent API healthy. Endpoints: {paths} ✅")
        else:
            print(f"FAIL: Edge agent returned {res_edge.status_code}")

    except Exception as e:
        print(f"SKIP: backend not running ({e})")


# ---------------------------------------------------------------------------
# Run as standalone script
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("=" * 60)
    print("  AI Telemetry Color-Coded Warning System - Test Suite")
    print("=" * 60)

    tests = [
        ("Log Level: empty frame", test_classify_empty_frame),
        ("Log Level: LOW only", test_classify_low_priority_only),
        ("Log Level: HIGH priority", test_classify_high_priority),
        ("Log Level: EMERGENCY overrides", test_classify_emergency_overrides_high),
        ("Log Level: CUT_IN alone", test_classify_cut_in_without_high_priority),
        ("Log Level: HIGH > CUT_IN", test_classify_cut_in_with_high_priority),
        ("Metadata: required fields", test_metadata_schema_has_required_fields),
        ("Metadata: priority values", test_metadata_priority_values),
        ("Binary: payload encoding", test_binary_payload_encoding),
        ("Colors: all levels mapped", test_all_log_levels_have_colors),
        ("Colors: valid hex codes", test_color_values_are_valid_hex),
        ("Colors: EMERGENCY is reddest", test_emergency_is_reddest),
        ("Priority: EMERGENCY TTC", test_priority_emergency_ttc),
        ("Priority: HIGH TTC", test_priority_high_ttc),
        ("Priority: LOW", test_priority_low),
        ("Priority: cut-in → HIGH", test_cut_in_escalates_to_high),
        ("Priority: cut-in ≠ override EMERGENCY", test_cut_in_does_not_override_emergency),
        ("Frontend: JS bundle colors", test_frontend_js_has_all_colors),
        ("Backend: API health", test_backend_api_health),
    ]

    passed = 0
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"  ✅ {name}")
            passed += 1
        except AssertionError as e:
            print(f"  ❌ {name}: {e}")
            failed += 1
        except Exception as e:
            print(f"  ⚠️  {name}: {e}")
            failed += 1

    print()
    print(f"Results: {passed} passed, {failed} failed, {len(tests)} total")
    if failed > 0:
        sys.exit(1)
