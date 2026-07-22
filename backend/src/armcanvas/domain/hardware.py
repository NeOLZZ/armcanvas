from __future__ import annotations

SUPPORTED_HARDWARE_MODELS = frozenset({"so101"})
SUPPORTED_KIT_VARIANTS = frozenset({"standard", "pro"})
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
        raise UnsafeHardwareProfileError("SO-101 套件版本只能是 Standard 或 Pro")
    expected_voltages = (5, 5) if kit_variant == "standard" else (5, 12)
    if (leader_voltage, follower_voltage) != expected_voltages:
        expected = "Leader 5V、Follower 5V" if kit_variant == "standard" else "Leader 5V、Follower 12V"
        raise UnsafeHardwareProfileError(f"{kit_variant.upper()} 版必须使用 {expected}")
    if leader_port == follower_port:
        raise UnsafeHardwareProfileError("Leader 和 Follower 不能绑定同一串口")
    if leader_serial_number and follower_serial_number and leader_serial_number == follower_serial_number:
        raise UnsafeHardwareProfileError("Leader 和 Follower 不能绑定同一个 USB 序列号")
    if not leader_port.startswith("/dev/") or not follower_port.startswith("/dev/"):
        raise UnsafeHardwareProfileError("串口必须是 /dev/ 下的设备节点")
    missing = [key for key in REQUIRED_SAFETY_CONFIRMATIONS if not safety_confirmations.get(key)]
    if missing:
        raise UnsafeHardwareProfileError("必须完成全部安全确认后才能保存硬件配置")
