from __future__ import annotations

from dataclasses import dataclass

SUPPORTED_HARDWARE_MODELS = frozenset({"so101"})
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


@dataclass(frozen=True, slots=True)
class HardwarePreflight:
    ready: bool
    blockers: tuple[str, ...]
    warnings: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "ready": self.ready,
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
        }


def validate_profile_values(
    *,
    model: str,
    leader_port: str,
    follower_port: str,
    safety_confirmations: dict[str, bool],
) -> None:
    if model not in SUPPORTED_HARDWARE_MODELS:
        raise UnsafeHardwareProfileError("当前阶段仅支持 SO-101")
    if leader_port == follower_port:
        raise UnsafeHardwareProfileError("Leader 和 Follower 不能绑定同一串口")
    if not leader_port.startswith("/dev/") or not follower_port.startswith("/dev/"):
        raise UnsafeHardwareProfileError("串口必须是 /dev/ 下的设备节点")
    missing = [key for key in REQUIRED_SAFETY_CONFIRMATIONS if not safety_confirmations.get(key)]
    if missing:
        raise UnsafeHardwareProfileError("必须完成全部安全确认后才能保存硬件 Profile")
