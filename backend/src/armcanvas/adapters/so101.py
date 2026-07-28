from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Literal

from armcanvas.adapters.lerobot import LeRobotAdapter
from armcanvas.devices.probe import DeviceProbe

type ArmRole = Literal["leader", "follower"]
type HardwareOperation = Literal[
    "setup_motors",
    "calibrate",
    "numeric_calibrate",
    "teleoperate",
]


class HardwareWriteDisabledError(PermissionError):
    pass


class HardwarePreflightError(RuntimeError):
    pass


def _device_arguments(role: ArmRole, port: str, profile_id: str) -> tuple[str, ...]:
    if role == "leader":
        return (
            "--teleop.type=so101_leader",
            f"--teleop.port={port}",
            f"--teleop.id=armcanvas-{profile_id}-leader",
        )
    return (
        "--robot.type=so101_follower",
        f"--robot.port={port}",
        f"--robot.id=armcanvas-{profile_id}-follower",
    )


def resolve_profile_ports(profile: Mapping[str, object]) -> dict[str, object]:
    """Resolve current device nodes by USB serial, then validate both ports."""

    devices = DeviceProbe().serial_ports()
    resolved = dict(profile)
    claimed_paths: set[str] = set()
    for role in ("leader", "follower"):
        configured_path = str(profile[f"{role}_port"])
        serial_number = profile.get(f"{role}_serial_number")
        if serial_number:
            matches = [device for device in devices if device.serial_number == serial_number]
            if len(matches) != 1:
                raise HardwarePreflightError(f"{role.title()} 的 USB 序列号当前匹配到 {len(matches)} 个串口")
            device = matches[0]
        else:
            device = next((item for item in devices if item.path == configured_path), None)
            if device is None:
                raise HardwarePreflightError(f"{role.title()} 端口 {configured_path} 不存在")
        if device.path in claimed_paths:
            raise HardwarePreflightError("Leader 和 Follower 解析到了同一串口")
        if not device.accessible:
            raise HardwarePreflightError(f"{role.title()} 端口 {device.path} 缺少读写权限")
        claimed_paths.add(device.path)
        resolved[f"{role}_port"] = device.path
    return resolved


class SO101CommandAdapter:
    """Builds only allow-listed LeRobot v0.6 commands for a persisted SO-101 profile."""

    def __init__(self) -> None:
        self.lerobot = LeRobotAdapter()

    def setup_motors(self, profile: Mapping[str, object], role: ArmRole) -> tuple[str, ...]:
        port = str(profile[f"{role}_port"])
        return self.lerobot.build_command(
            "setup_motors",
            _device_arguments(role, port, str(profile["id"])),
        )

    def calibrate(self, profile: Mapping[str, object], role: ArmRole) -> tuple[str, ...]:
        port = str(profile[f"{role}_port"])
        return self.lerobot.build_command(
            "calibrate",
            _device_arguments(role, port, str(profile["id"])),
        )

    def numeric_calibrate(
        self, profile: Mapping[str, object], role: ArmRole
    ) -> tuple[str, ...]:
        self.lerobot.assert_compatible_installation()
        return (
            str(Path(sys.executable).resolve(strict=False)),
            "-m",
            "armcanvas.hardware.numeric_calibration_worker",
            f"--port={profile[f'{role}_port']}",
            f"--profile-id={profile['id']}",
            f"--role={role}",
        )

    def teleoperate(self, profile: Mapping[str, object]) -> tuple[str, ...]:
        self.lerobot.assert_compatible_installation()
        profile_id = str(profile["id"])
        return (
            str(Path(sys.executable).resolve(strict=False)),
            "-m",
            "armcanvas.hardware.teleop_worker",
            f"--leader-port={profile['leader_port']}",
            f"--follower-port={profile['follower_port']}",
            f"--profile-id={profile_id}",
            "--fps=30",
            "--max-relative-target=5.0",
        )

    def capture(self, spec_path: Path) -> tuple[str, ...]:
        self.lerobot.assert_compatible_installation()
        return (
            str(Path(sys.executable).resolve(strict=False)),
            "-m",
            "armcanvas.capture.worker",
            f"--spec={spec_path}",
        )
