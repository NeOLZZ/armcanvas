from __future__ import annotations

SUPPORTED_HARDWARE_MODELS = frozenset({"so101"})
SUPPORTED_KIT_VARIANTS = frozenset({"pro"})
REQUIRED_SAFETY_CONFIRMATIONS = (
    "workspace_clear",
    "power_wiring_checked",
    "voltage_checked",
    "emergency_stop_ready",
)


class HardwareProfileNotFoundError(LookupError):
    pass


class UnsafeHardwareProfileError(ValueError):
    pass


def validate_profile_values(
    *,
    model: str,
    kit_variant: str,
    leader_port: str,
    follower_port: str,
    leader_serial_number: str | None,
    follower_serial_number: str | None,
    leader_voltage: int,
    follower_voltage: int,
    safety_confirmations: dict[str, bool],
) -> None:
    if model not in SUPPORTED_HARDWARE_MODELS:
        raise UnsafeHardwareProfileError("当前阶段仅支持 SO-101")
    if kit_variant not in SUPPORTED_KIT_VARIANTS:
        raise UnsafeHardwareProfileError("ArmCanvas 当前仅支持 SO-101 Pro")
    if (leader_voltage, follower_voltage) != (5, 12):
        raise UnsafeHardwareProfileError("SO-101 Pro 必须使用 Leader 5V、Follower 12V")
    if leader_port == follower_port:
        raise UnsafeHardwareProfileError("Leader 和 Follower 不能绑定同一串口")
    if leader_serial_number and follower_serial_number and leader_serial_number == follower_serial_number:
        raise UnsafeHardwareProfileError("Leader 和 Follower 不能绑定同一个 USB 序列号")
    if not leader_port.startswith("/dev/") or not follower_port.startswith("/dev/"):
        raise UnsafeHardwareProfileError("串口必须是 /dev/ 下的设备节点")
    missing = [key for key in REQUIRED_SAFETY_CONFIRMATIONS if not safety_confirmations.get(key)]
    if missing:
        raise UnsafeHardwareProfileError("必须完成全部安全确认后才能保存硬件配置")
