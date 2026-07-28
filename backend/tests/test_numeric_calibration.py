from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from armcanvas.hardware.numeric_calibration_worker import (
    FULL_TURN_MOTOR,
    MOTOR_NAMES,
    RANGE_MOTOR_NAMES,
    _capture_endpoints,
    _emit_live_positions,
    _entry_payload,
    _initial_entry_payload,
    _missing_endpoint_captures,
    calculate_midpoints,
    validate_entries,
)


def _entries() -> list[dict[str, int | str]]:
    return [
        {
            "motor": motor,
            "midpoint_raw": 2000 + index,
            "endpoint_a_raw": 500,
            "endpoint_b_raw": 3500,
            "drive_mode": 0,
        }
        for index, motor in enumerate(MOTOR_NAMES)
    ]


def test_numeric_calibration_sorts_endpoints_and_calculates_midpoint() -> None:
    entries = _entries()
    entries[0]["endpoint_a_raw"] = 3500
    entries[0]["endpoint_b_raw"] = 500

    values = calculate_midpoints(entries)

    assert values["shoulder_pan"]["range_min_raw"] == 500
    assert values["shoulder_pan"]["range_max_raw"] == 3500
    assert values["shoulder_pan"]["midpoint_raw"] == 2000


def test_numeric_calibration_converts_raw_values_to_lerobot_coordinates() -> None:
    values = validate_entries(_entries())

    assert values["shoulder_pan"]["homing_offset"] == -47
    assert values["shoulder_pan"]["range_min"] == 547
    assert values["shoulder_pan"]["range_max"] == 3547
    assert values["shoulder_lift"]["homing_offset"] == -46


def test_numeric_calibration_unwraps_endpoints_across_encoder_zero() -> None:
    entries = _entries()
    entries[0].update(
        midpoint_raw=8,
        endpoint_a_raw=2863,
        endpoint_b_raw=1206,
    )

    calculated = calculate_midpoints(entries)
    assert calculated["shoulder_pan"]["midpoint_raw"] == 4082
    assert calculated["shoulder_pan"]["range_min_raw"] == 2863
    assert calculated["shoulder_pan"]["range_max_raw"] == 1206

    entries[0]["midpoint_raw"] = calculated["shoulder_pan"]["midpoint_raw"]
    values = validate_entries(entries)
    assert values["shoulder_pan"]["homing_offset"] == 2035
    assert values["shoulder_pan"]["range_min"] == 828
    assert values["shoulder_pan"]["range_max"] == 3267


def test_saved_calibration_converts_back_to_raw_endpoints_with_wraparound() -> None:
    calibration = {
        motor: SimpleNamespace(
            homing_offset=-2039 if motor == "shoulder_pan" else 0,
            range_min=806 if motor == "shoulder_pan" else 0,
            range_max=3245 if motor == "shoulder_pan" else 4095,
            drive_mode=0,
        )
        for motor in MOTOR_NAMES
    }

    entries = _entry_payload(calibration)
    shoulder_pan = next(item for item in entries if item["motor"] == "shoulder_pan")

    assert shoulder_pan["midpoint_raw"] == 8
    assert shoulder_pan["endpoint_a_raw"] == 2863
    assert shoulder_pan["endpoint_b_raw"] == 1206


def test_session_start_uses_current_pose_as_reference_and_skips_unencodable_4095() -> None:
    positions = {motor: 1000 for motor in MOTOR_NAMES}
    positions["shoulder_pan"] = 4095

    entries = _initial_entry_payload(positions)
    shoulder_pan = next(item for item in entries if item["motor"] == "shoulder_pan")
    wrist_roll = next(item for item in entries if item["motor"] == FULL_TURN_MOTOR)

    assert shoulder_pan["midpoint_raw"] == 0
    assert wrist_roll["endpoint_a_raw"] == 0
    assert wrist_roll["endpoint_b_raw"] == 4095


def test_wrist_roll_uses_full_turn_without_endpoint_range() -> None:
    entries = _entries()
    wrist_roll = next(item for item in entries if item["motor"] == FULL_TURN_MOTOR)
    wrist_roll["endpoint_a_raw"] = 1234
    wrist_roll["endpoint_b_raw"] = 1234

    values = validate_entries(entries)

    assert values[FULL_TURN_MOTOR]["range_min"] == 0
    assert values[FULL_TURN_MOTOR]["range_max"] == 4095


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("midpoint_raw", 4095, "中点必须在"),
        ("endpoint_a_raw", 3450, "范围过窄"),
        ("endpoint_b_raw", 550, "范围过窄"),
        ("drive_mode", 1, "必须使用标准方向"),
    ],
)
def test_numeric_calibration_rejects_unsafe_values(
    field: str, value: int, message: str
) -> None:
    entries = _entries()
    entries[0][field] = value

    with pytest.raises(ValueError, match=message):
        validate_entries(entries)


def test_numeric_calibration_rejects_center_outside_endpoints() -> None:
    entries = _entries()
    entries[0]["midpoint_raw"] = 1000

    with pytest.raises(ValueError, match="起始姿态不在两个端点之间"):
        validate_entries(entries)


def test_numeric_calibration_requires_each_motor_exactly_once() -> None:
    entries = _entries()
    entries[-1]["motor"] = "shoulder_pan"

    with pytest.raises(ValueError, match="重复"):
        validate_entries(entries)


def test_endpoint_button_reads_live_position_and_preserves_start_reference() -> None:
    class FakeBus:
        def sync_read(self, name, motors, *, normalize):
            assert name == "Present_Position"
            assert motors == ["shoulder_pan"]
            assert normalize is False
            return {"shoulder_pan": 900}

    entries = _entries()
    captured = _capture_endpoints(
        FakeBus(),
        entries,
        endpoint="a",
        motor="shoulder_pan",
    )

    assert captured[0]["endpoint_a_raw"] == 900
    assert captured[0]["midpoint_raw"] == 2000
    assert captured[1] == entries[1]


def test_range_confirmation_requires_both_endpoints_except_wrist_roll() -> None:
    captured = {motor: {"a", "b"} for motor in RANGE_MOTOR_NAMES}
    captured["gripper"].remove("b")

    assert _missing_endpoint_captures(captured) == ["gripper 端点 B"]
    captured["gripper"].add("b")
    assert _missing_endpoint_captures(captured) == []


def test_wrist_roll_endpoint_capture_is_rejected() -> None:
    class FakeBus:
        pass

    with pytest.raises(ValueError, match="固定全量程"):
        _capture_endpoints(
            FakeBus(),
            _entries(),
            endpoint="a",
            motor=FULL_TURN_MOTOR,
        )


def test_live_positions_are_emitted_as_transient_telemetry(capsys) -> None:
    class FakeBus:
        def sync_read(self, name, motors, *, normalize):
            assert name == "Present_Position"
            assert motors == list(MOTOR_NAMES)
            assert normalize is False
            return {motor: 1000 + index for index, motor in enumerate(MOTOR_NAMES)}

    _emit_live_positions(FakeBus(), 7)

    line = capsys.readouterr().out.strip()
    marker = "__ARMCANVAS_NUMERIC_CALIBRATION_LIVE__"
    assert line.startswith(marker)
    payload = json.loads(line.removeprefix(marker))
    assert payload["sequence"] == 7
    assert payload["positions"]["shoulder_pan"] == 1000
    assert payload["positions"]["gripper"] == 1005
