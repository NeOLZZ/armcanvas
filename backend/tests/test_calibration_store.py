from __future__ import annotations

import json
from pathlib import Path

from armcanvas.hardware.calibration_store import CalibrationStore
from armcanvas.paths import AppPaths


def _paths(tmp_path: Path) -> AppPaths:
    return AppPaths(
        data=tmp_path / "data",
        cache=tmp_path / "cache",
        config=tmp_path / "config",
        logs=tmp_path / "data/logs",
        outputs=tmp_path / "data/outputs",
    )


def _payload() -> dict[str, dict[str, int]]:
    motors = (
        "shoulder_pan",
        "shoulder_lift",
        "elbow_flex",
        "wrist_flex",
        "wrist_roll",
        "gripper",
    )
    return {
        motor: {
            "id": index,
            "drive_mode": 0,
            "homing_offset": 0,
            "range_min": 0 if motor == "wrist_roll" else 500,
            "range_max": 4095 if motor == "wrist_roll" else 3500,
        }
        for index, motor in enumerate(motors, start=1)
    }


def test_valid_legacy_file_is_recovered_for_equivalent_profile(tmp_path: Path) -> None:
    store = CalibrationStore(_paths(tmp_path))
    old_profile = {"id": "old-profile"}
    current_profile = {"id": "current-profile"}
    old_path = store.path_for("old-profile", "leader")
    old_path.parent.mkdir(parents=True, exist_ok=True)
    old_path.write_text(json.dumps(_payload()), encoding="utf-8")

    record = store.inspect(
        current_profile,
        "leader",
        [current_profile, old_profile],
    )

    assert record is not None
    assert record.source_profile_id == "old-profile"
    assert record.recovered_from_equivalent_profile is True
    assert store.path_for("current-profile", "leader").read_bytes() == old_path.read_bytes()


def test_invalid_calibration_file_is_not_accepted(tmp_path: Path) -> None:
    store = CalibrationStore(_paths(tmp_path))
    profile = {"id": "profile"}
    path = store.path_for("profile", "follower")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"shoulder_pan": {"id": 1}}', encoding="utf-8")

    assert store.inspect(profile, "follower", [profile]) is None
