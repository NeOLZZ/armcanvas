from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from armcanvas.adapters import lerobot as lerobot_module
from armcanvas.adapters import so101 as so101_module
from armcanvas.adapters.so101 import SO101CommandAdapter, resolve_profile_ports

PROFILE = {
    "id": "profile-id",
    "leader_port": "/dev/ttyACM0",
    "follower_port": "/dev/ttyACM1",
}


def test_setup_and_calibration_commands_are_structured(monkeypatch) -> None:
    monkeypatch.setattr(lerobot_module.shutil, "which", lambda command: f"/opt/bin/{command}")
    monkeypatch.setattr(
        lerobot_module,
        "assert_safe_lerobot_installation",
        lambda: SimpleNamespace(installed=True, version="0.6.0"),
    )
    adapter = SO101CommandAdapter()

    setup = adapter.setup_motors(PROFILE, "leader")
    calibrate = adapter.calibrate(PROFILE, "follower")

    assert setup[0] == str(Path("/opt/bin/lerobot-setup-motors"))
    assert "--teleop.type=so101_leader" in setup
    assert "--teleop.port=/dev/ttyACM0" in setup
    assert "--robot.type=so101_follower" in calibrate
    assert "--robot.port=/dev/ttyACM1" in calibrate


def test_teleoperation_uses_internal_isolated_worker(monkeypatch) -> None:
    monkeypatch.setattr(
        lerobot_module,
        "assert_safe_lerobot_installation",
        lambda: SimpleNamespace(installed=True, version="0.6.0"),
    )
    command = SO101CommandAdapter().teleoperate(PROFILE)

    assert command[1:3] == ("-m", "armcanvas.hardware.teleop_worker")
    assert "--leader-port=/dev/ttyACM0" in command
    assert "--follower-port=/dev/ttyACM1" in command
    assert "--max-relative-target=5.0" in command


def test_numeric_calibration_uses_internal_isolated_worker(monkeypatch) -> None:
    monkeypatch.setattr(
        lerobot_module,
        "assert_safe_lerobot_installation",
        lambda: SimpleNamespace(installed=True, version="0.6.0"),
    )
    command = SO101CommandAdapter().numeric_calibrate(PROFILE, "leader")

    assert command[1:3] == ("-m", "armcanvas.hardware.numeric_calibration_worker")
    assert "--port=/dev/ttyACM0" in command
    assert "--profile-id=profile-id" in command
    assert "--role=leader" in command


def test_profile_ports_follow_saved_usb_serial_numbers(monkeypatch) -> None:
    devices = (
        SimpleNamespace(path="/dev/ttyACM1", serial_number="leader-sn", accessible=True),
        SimpleNamespace(path="/dev/ttyACM0", serial_number="follower-sn", accessible=True),
    )
    monkeypatch.setattr(
        so101_module,
        "DeviceProbe",
        lambda: SimpleNamespace(serial_ports=lambda: devices),
    )

    resolved = resolve_profile_ports(
        {
            **PROFILE,
            "leader_serial_number": "leader-sn",
            "follower_serial_number": "follower-sn",
        }
    )

    assert resolved["leader_port"] == "/dev/ttyACM1"
    assert resolved["follower_port"] == "/dev/ttyACM0"
