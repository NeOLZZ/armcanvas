from __future__ import annotations

import argparse
import copy
import json
import os
import queue
import signal
import sys
import tempfile
import time
from collections.abc import Mapping
from pathlib import Path
from threading import Event, Thread
from typing import Any

from armcanvas.compat.guard import assert_safe_lerobot_installation

MARKER = "__ARMCANVAS_NUMERIC_CALIBRATION__"
LIVE_MARKER = "__ARMCANVAS_NUMERIC_CALIBRATION_LIVE__"
MOTOR_NAMES = (
    "shoulder_pan",
    "shoulder_lift",
    "elbow_flex",
    "wrist_flex",
    "wrist_roll",
    "gripper",
)
FULL_TURN_MOTOR = "wrist_roll"
RANGE_MOTOR_NAMES = tuple(motor for motor in MOTOR_NAMES if motor != FULL_TURN_MOTOR)
ENCODER_RESOLUTION = 4096
HALF_TURN = 2047
MAX_RAW_POSITION = 4095
MIN_RANGE_WIDTH = 100
MAX_JOG_DELTA = 5.0
LIVE_SAMPLE_INTERVAL_S = 0.1
STOP = Event()


def _emit(event: str, **payload: object) -> None:
    print(
        MARKER + json.dumps({"event": event, **payload}, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )


def _read_positions(bus: Any) -> dict[str, int]:
    return {
        motor: int(value)
        for motor, value in bus.sync_read(
            "Present_Position", list(MOTOR_NAMES), normalize=False
        ).items()
    }


def _emit_live_positions(bus: Any, sequence: int) -> None:
    print(
        LIVE_MARKER
        + json.dumps(
            {
                "sequence": sequence,
                "sampled_at_ms": time.time_ns() // 1_000_000,
                "positions": _read_positions(bus),
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        flush=True,
    )


def _require_integer(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label} 必须是整数")
    return value


def _circular_delta(value: int, reference: int) -> int:
    """Return the signed 12-bit encoder delta nearest to a reference pose."""

    return (value - reference + ENCODER_RESOLUTION // 2) % ENCODER_RESOLUTION - (
        ENCODER_RESOLUTION // 2
    )


def _unwrapped_endpoints(
    endpoint_a_raw: int,
    endpoint_b_raw: int,
    reference_raw: int,
    motor_name: str,
) -> tuple[int, int]:
    endpoint_a = reference_raw + _circular_delta(endpoint_a_raw, reference_raw)
    endpoint_b = reference_raw + _circular_delta(endpoint_b_raw, reference_raw)
    range_min, range_max = sorted((endpoint_a, endpoint_b))
    if range_max - range_min < MIN_RANGE_WIDTH:
        raise ValueError(f"{motor_name} 范围过窄，至少需要 {MIN_RANGE_WIDTH} 个计数")
    if not range_min < reference_raw < range_max:
        raise ValueError(
            f"{motor_name} 的会话起始姿态不在两个端点之间，请把关节放回中间位置后重新开始"
        )
    return range_min, range_max


def _parse_entries(entries: object) -> dict[str, dict[str, int]]:
    if not isinstance(entries, list) or len(entries) != len(MOTOR_NAMES):
        raise ValueError("必须提交 6 个舵机的完整校准值")
    parsed: dict[str, dict[str, int]] = {}
    for item in entries:
        if not isinstance(item, Mapping):
            raise ValueError("舵机校准项格式不正确")
        motor = item.get("motor")
        if motor not in MOTOR_NAMES or motor in parsed:
            raise ValueError("舵机名称重复或不受支持")
        motor_name = str(motor)
        midpoint_raw = _require_integer(item.get("midpoint_raw"), f"{motor_name} 中点")
        endpoint_a_raw = _require_integer(item.get("endpoint_a_raw"), f"{motor_name} 端点 A")
        endpoint_b_raw = _require_integer(item.get("endpoint_b_raw"), f"{motor_name} 端点 B")
        drive_mode = _require_integer(item.get("drive_mode", 0), f"{motor_name} 方向")
        if not 0 <= midpoint_raw <= MAX_RAW_POSITION - 1:
            raise ValueError(f"{motor_name} 中点必须在 0～4094")
        if not 0 <= endpoint_a_raw <= MAX_RAW_POSITION:
            raise ValueError(f"{motor_name} 端点 A 必须在 0～4095")
        if not 0 <= endpoint_b_raw <= MAX_RAW_POSITION:
            raise ValueError(f"{motor_name} 端点 B 必须在 0～4095")
        if drive_mode != 0:
            raise ValueError(f"{motor_name} 在 LeRobot v0.6 度数模式下必须使用标准方向 0")
        parsed[motor_name] = {
            "midpoint_raw": midpoint_raw,
            "endpoint_a_raw": endpoint_a_raw,
            "endpoint_b_raw": endpoint_b_raw,
            "drive_mode": drive_mode,
        }
    if set(parsed) != set(MOTOR_NAMES):
        raise ValueError("校准值必须覆盖固定的 6 个 SO-101 舵机")
    return parsed


def calculate_midpoints(entries: object) -> dict[str, dict[str, int]]:
    """Unwrap endpoints around the starting pose and calculate physical centers."""

    calculated = _parse_entries(entries)
    for motor_name, values in calculated.items():
        if motor_name == FULL_TURN_MOTOR:
            values["range_min_raw"] = 0
            values["range_max_raw"] = MAX_RAW_POSITION
            continue
        range_min_raw, range_max_raw = _unwrapped_endpoints(
            values["endpoint_a_raw"],
            values["endpoint_b_raw"],
            values["midpoint_raw"],
            motor_name,
        )
        midpoint_raw = ((range_min_raw + range_max_raw) // 2) % ENCODER_RESOLUTION
        values["midpoint_raw"] = 0 if midpoint_raw == MAX_RAW_POSITION else midpoint_raw
        values["range_min_raw"] = range_min_raw % ENCODER_RESOLUTION
        values["range_max_raw"] = range_max_raw % ENCODER_RESOLUTION
    return calculated


def validate_entries(entries: object) -> dict[str, dict[str, int]]:
    """Validate endpoints and convert raw values to LeRobot calibration coordinates."""

    validated = _parse_entries(entries)
    for motor_name, values in validated.items():
        midpoint_raw = values["midpoint_raw"]
        homing_offset = midpoint_raw - HALF_TURN
        if motor_name == FULL_TURN_MOTOR:
            values["range_min_raw"] = 0
            values["range_max_raw"] = MAX_RAW_POSITION
            values["homing_offset"] = homing_offset
            values["range_min"] = 0
            values["range_max"] = MAX_RAW_POSITION
            continue
        range_min_raw, range_max_raw = _unwrapped_endpoints(
            values["endpoint_a_raw"],
            values["endpoint_b_raw"],
            midpoint_raw,
            motor_name,
        )
        range_positions = sorted(
            (
                (values["endpoint_a_raw"] - homing_offset) % ENCODER_RESOLUTION,
                (values["endpoint_b_raw"] - homing_offset) % ENCODER_RESOLUTION,
            )
        )
        range_min, range_max = range_positions
        if not range_min < HALF_TURN < range_max:
            raise ValueError(
                f"{motor_name} 的中心值没有位于两个端点之间，请调整中心值"
            )
        values["range_min_raw"] = range_min_raw % ENCODER_RESOLUTION
        values["range_max_raw"] = range_max_raw % ENCODER_RESOLUTION
        values["homing_offset"] = homing_offset
        values["range_min"] = range_min
        values["range_max"] = range_max
    return validated


def _entry_payload(calibration: Mapping[str, Any]) -> list[dict[str, int | str]]:
    result: list[dict[str, int | str]] = []
    for motor in MOTOR_NAMES:
        value = calibration[motor]
        result.append(
            {
                "motor": motor,
                "midpoint_raw": max(
                    0,
                    min(MAX_RAW_POSITION - 1, int(value.homing_offset) + HALF_TURN),
                ),
                "endpoint_a_raw": (
                    0
                    if motor == FULL_TURN_MOTOR
                    else (int(value.range_min) + int(value.homing_offset))
                    % ENCODER_RESOLUTION
                ),
                "endpoint_b_raw": (
                    MAX_RAW_POSITION
                    if motor == FULL_TURN_MOTOR
                    else (int(value.range_max) + int(value.homing_offset))
                    % ENCODER_RESOLUTION
                ),
                "drive_mode": int(value.drive_mode),
            }
        )
    return result


def _initial_entry_payload(positions: Mapping[str, int]) -> list[dict[str, int | str]]:
    return [
        {
            "motor": motor,
            "midpoint_raw": (
                0 if int(positions[motor]) == MAX_RAW_POSITION else int(positions[motor])
            ),
            "endpoint_a_raw": 0 if motor == FULL_TURN_MOTOR else int(positions[motor]),
            "endpoint_b_raw": (
                MAX_RAW_POSITION if motor == FULL_TURN_MOTOR else int(positions[motor])
            ),
            "drive_mode": 0,
        }
        for motor in MOTOR_NAMES
    ]


def _make_device(role: str, port: str, profile_id: str) -> Any:
    if role == "leader":
        from lerobot.teleoperators.so_leader.config_so_leader import SO101LeaderConfig
        from lerobot.teleoperators.so_leader.so_leader import SO101Leader

        return SO101Leader(
            SO101LeaderConfig(port=port, id=f"armcanvas-{profile_id}-leader", use_degrees=True)
        )

    from lerobot.robots.so_follower.config_so_follower import SO101FollowerConfig
    from lerobot.robots.so_follower.so_follower import SO101Follower

    return SO101Follower(
        SO101FollowerConfig(
            port=port,
            id=f"armcanvas-{profile_id}-follower",
            use_degrees=True,
            max_relative_target=5.0,
            disable_torque_on_disconnect=True,
        )
    )


def _to_motor_calibration(
    values: Mapping[str, Mapping[str, int]], motors: Mapping[str, Any]
) -> dict[str, Any]:
    from lerobot.motors import MotorCalibration

    return {
        motor: MotorCalibration(
            id=int(motors[motor].id),
            drive_mode=int(values[motor]["drive_mode"]),
            homing_offset=int(values[motor]["homing_offset"]),
            range_min=int(values[motor]["range_min"]),
            range_max=int(values[motor]["range_max"]),
        )
        for motor in MOTOR_NAMES
    }


def _factory_calibration(motors: Mapping[str, Any]) -> dict[str, Any]:
    from lerobot.motors import MotorCalibration

    return {
        motor: MotorCalibration(
            id=int(motors[motor].id),
            drive_mode=0,
            homing_offset=0,
            range_min=0,
            range_max=MAX_RAW_POSITION,
        )
        for motor in MOTOR_NAMES
    }


def _snapshot(
    bus: Any,
    entries: list[dict[str, int | str]],
    *,
    stage: str,
    saved: bool,
    captured_endpoints: Mapping[str, set[str]],
) -> None:
    positions = _read_positions(bus)
    _emit(
        "state",
        stage=stage,
        saved=saved,
        torque_enabled=False,
        positions=positions,
        entries=entries,
        captured_endpoints={
            motor: sorted(captured_endpoints.get(motor, set()))
            for motor in MOTOR_NAMES
        },
    )


def _write_calibration_file(device: Any) -> None:
    device.calibration_fpath.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{device.calibration_fpath.name}.",
        suffix=".tmp",
        dir=device.calibration_fpath.parent,
    )
    os.close(fd)
    temporary_path = Path(temporary_name)
    try:
        device._save_calibration(temporary_path)
        os.replace(temporary_path, device.calibration_fpath)
    finally:
        temporary_path.unlink(missing_ok=True)


def _capture_endpoints(
    bus: Any,
    entries: list[dict[str, int | str]],
    *,
    endpoint: str,
    motor: str | None = None,
) -> list[dict[str, int | str]]:
    if endpoint not in {"a", "b"}:
        raise ValueError("端点只能是 A 或 B")
    if motor == FULL_TURN_MOTOR:
        raise ValueError("第 5 轴 wrist_roll 使用固定全量程，不需要记录端点")
    motors = [motor] if motor is not None else list(RANGE_MOTOR_NAMES)
    if any(name not in MOTOR_NAMES for name in motors):
        raise ValueError("不支持这个舵机")
    positions = bus.sync_read("Present_Position", motors, normalize=False)
    field = "endpoint_a_raw" if endpoint == "a" else "endpoint_b_raw"
    result = copy.deepcopy(entries)
    for entry in result:
        motor_name = str(entry["motor"])
        if motor_name not in positions:
            continue
        entry[field] = int(positions[motor_name])
    return result


def _missing_endpoint_captures(
    captured_endpoints: Mapping[str, set[str]],
) -> list[str]:
    return [
        f"{motor} 端点 {endpoint.upper()}"
        for motor in RANGE_MOTOR_NAMES
        for endpoint in ("a", "b")
        if endpoint not in captured_endpoints.get(motor, set())
    ]


def _jog(bus: Any, motor: str, delta: float) -> None:
    if motor not in MOTOR_NAMES:
        raise ValueError("不支持这个舵机")
    if not -MAX_JOG_DELTA <= delta <= MAX_JOG_DELTA or delta == 0:
        raise ValueError("单次点动必须在 -5～5 之间且不能为 0")

    current = float(bus.read("Present_Position", motor))
    target = current + delta
    calibration = bus.calibration[motor]
    if motor == "gripper":
        lower, upper = 2.0, 98.0
    else:
        midpoint = (calibration.range_min + calibration.range_max) / 2
        lower = (calibration.range_min - midpoint) * 360 / MAX_RAW_POSITION + 2.0
        upper = (calibration.range_max - midpoint) * 360 / MAX_RAW_POSITION - 2.0
    if not lower <= target <= upper:
        raise ValueError("点动目标过于接近已保存的机械限位")

    bus.write("Goal_Position", motor, current)
    bus.enable_torque(motor)
    try:
        steps = max(2, int(abs(delta)))
        for index in range(1, steps + 1):
            if STOP.is_set():
                break
            bus.write("Goal_Position", motor, current + delta * index / steps)
            STOP.wait(0.08)
    finally:
        bus.disable_torque(motor)


def _command_reader(commands: queue.Queue[dict[str, object]]) -> None:
    for line in sys.stdin:
        try:
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError("命令必须是 JSON 对象")
            commands.put(value)
        except (json.JSONDecodeError, ValueError) as exc:
            _emit("command_error", message=f"无法解析页面命令：{exc}")
    STOP.set()


def main() -> None:
    parser = argparse.ArgumentParser(description="ArmCanvas SO-101 numeric calibration worker")
    parser.add_argument("--port", required=True)
    parser.add_argument("--profile-id", required=True)
    parser.add_argument("--role", choices=("leader", "follower"), required=True)
    args = parser.parse_args()

    def stop(_signum: int, _frame: object) -> None:
        STOP.set()

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    assert_safe_lerobot_installation()
    from lerobot.motors.feetech import OperatingMode

    device = _make_device(args.role, args.port, args.profile_id)
    bus = device.bus
    backup: dict[str, Any] | None = None
    saved = False
    locked_ranges: dict[str, tuple[int, int]] | None = None
    captured_endpoints = {motor: set() for motor in MOTOR_NAMES}
    entries: list[dict[str, int | str]]
    commands: queue.Queue[dict[str, object]] = queue.Queue()
    try:
        bus.connect()
        bus.disable_torque()
        backup = copy.deepcopy(bus.read_calibration())
        bus.configure_motors()
        for motor in MOTOR_NAMES:
            bus.write("Operating_Mode", motor, OperatingMode.POSITION.value)
        bus.write_calibration(_factory_calibration(bus.motors))
        reference_positions = _read_positions(bus)
        entries = _initial_entry_payload(reference_positions)
        Thread(target=_command_reader, args=(commands,), daemon=True).start()
        _emit(
            "ready",
            role=args.role,
            port=args.port,
            message=(
                "舵机已释放扭矩；当前姿态已记录为环形编码参考，"
                "第 5 轴固定使用 0～4095 全量程"
            ),
        )
        _snapshot(
            bus,
            entries,
            stage="range",
            saved=False,
            captured_endpoints=captured_endpoints,
        )

        live_sequence = 0
        next_live_sample_at = time.monotonic()
        while not STOP.is_set():
            try:
                command = commands.get(timeout=0.05)
            except queue.Empty:
                now = time.monotonic()
                if now >= next_live_sample_at:
                    live_sequence += 1
                    _emit_live_positions(bus, live_sequence)
                    next_live_sample_at = now + LIVE_SAMPLE_INTERVAL_S
                continue
            action = command.get("action")
            try:
                if action == "snapshot":
                    _snapshot(
                        bus,
                        entries,
                        stage="midpoint" if locked_ranges is not None else "range",
                        saved=saved,
                        captured_endpoints=captured_endpoints,
                    )
                elif action == "capture_reference":
                    if locked_ranges is not None:
                        raise ValueError("端点已经确认，不能再修改会话参考姿态")
                    reference_positions = _read_positions(bus)
                    entries = _initial_entry_payload(reference_positions)
                    captured_endpoints = {motor: set() for motor in MOTOR_NAMES}
                    _emit(
                        "reference_captured",
                        message="当前姿态已设为环形编码参考，之前记录的端点已清空",
                    )
                    _snapshot(
                        bus,
                        entries,
                        stage="range",
                        saved=False,
                        captured_endpoints=captured_endpoints,
                    )
                elif action in {"capture_endpoint", "capture_all_endpoints"}:
                    if locked_ranges is not None:
                        raise ValueError("端点已经确认；如需重采，请取消后重新开始")
                    endpoint = str(command.get("endpoint", ""))
                    motor = (
                        str(command.get("motor", ""))
                        if action == "capture_endpoint"
                        else None
                    )
                    entries = _capture_endpoints(
                        bus,
                        entries,
                        endpoint=endpoint,
                        motor=motor,
                    )
                    endpoint_motors = (
                        [motor] if motor is not None else list(RANGE_MOTOR_NAMES)
                    )
                    for motor_name in endpoint_motors:
                        captured_endpoints[motor_name].add(endpoint)
                    _emit(
                        "endpoint_captured",
                        endpoint=endpoint,
                        motor=motor,
                        message=(
                            f"{motor} 的端点 {endpoint.upper()} 已记录"
                            if motor
                            else f"五个限位轴的端点 {endpoint.upper()} 已记录"
                        ),
                    )
                    _snapshot(
                        bus,
                        entries,
                        stage="range",
                        saved=False,
                        captured_endpoints=captured_endpoints,
                    )
                elif action == "set_ranges":
                    missing = _missing_endpoint_captures(captured_endpoints)
                    if missing:
                        raise ValueError(
                            "请先用“记录当前”完成全部端点采集："
                            + "、".join(missing)
                        )
                    values = calculate_midpoints(command.get("entries"))
                    locked_ranges = {
                        motor: (values[motor]["range_min_raw"], values[motor]["range_max_raw"])
                        for motor in MOTOR_NAMES
                    }
                    entries = [
                        {
                            "motor": motor,
                            "midpoint_raw": values[motor]["midpoint_raw"],
                            "endpoint_a_raw": values[motor]["range_min_raw"],
                            "endpoint_b_raw": values[motor]["range_max_raw"],
                            "drive_mode": values[motor]["drive_mode"],
                        }
                        for motor in MOTOR_NAMES
                    ]
                    _emit(
                        "ranges_locked",
                        message=(
                            "五个限位轴的端点已确认并计算中心；"
                            "第 5 轴沿用会话开始时的中心参考"
                        ),
                    )
                    _snapshot(
                        bus,
                        entries,
                        stage="midpoint",
                        saved=False,
                        captured_endpoints=captured_endpoints,
                    )
                elif action == "save":
                    values = validate_entries(command.get("entries"))
                    requested_ranges = {
                        motor: (values[motor]["range_min_raw"], values[motor]["range_max_raw"])
                        for motor in MOTOR_NAMES
                    }
                    if requested_ranges != locked_ranges:
                        raise ValueError("端点数值有变化，请先重新执行“确认端点并计算中心”")
                    calibration = _to_motor_calibration(values, bus.motors)
                    bus.write_calibration(calibration)
                    device.calibration = calibration
                    bus.calibration = calibration
                    _write_calibration_file(device)
                    saved = True
                    entries = _entry_payload(calibration)
                    _emit(
                        "saved",
                        calibration_path=str(device.calibration_fpath),
                        message="校准已写入舵机并保存为 LeRobot v0.6 校准文件",
                    )
                    _snapshot(
                        bus,
                        entries,
                        stage="verify",
                        saved=True,
                        captured_endpoints=captured_endpoints,
                    )
                elif action == "jog":
                    if not saved:
                        raise ValueError("请先保存校准，再进行低速点动")
                    if command.get("confirm_motion") is not True:
                        raise ValueError("未确认本次真实机械臂点动")
                    motor = str(command.get("motor", ""))
                    delta_value = command.get("delta")
                    if isinstance(delta_value, bool) or not isinstance(delta_value, (int, float)):
                        raise ValueError("点动角度必须是数字")
                    delta = float(delta_value)
                    _jog(bus, motor, delta)
                    _emit("jog_completed", motor=motor, delta=delta, message="点动完成，扭矩已释放")
                    _snapshot(
                        bus,
                        entries,
                        stage="verify",
                        saved=True,
                        captured_endpoints=captured_endpoints,
                    )
                elif action == "finish":
                    if not saved:
                        raise ValueError("尚未保存校准；如需放弃，请使用“取消并恢复原值”")
                    _emit("finished", message="数值校准会话已完成")
                    return
                else:
                    raise ValueError("不支持的数值校准命令")
            except Exception as exc:  # noqa: BLE001 - command errors stay inside the isolated session
                _emit("command_error", message=str(exc))
    finally:
        cleanup_errors: list[str] = []
        if bus.is_connected:
            try:
                bus.disable_torque()
            except Exception as exc:  # noqa: BLE001
                cleanup_errors.append(f"释放扭矩失败：{exc!r}")
            if not saved and backup is not None:
                try:
                    bus.write_calibration(backup)
                    _emit("restored", message="未保存的数值校准已撤销，舵机原值已恢复")
                except Exception as exc:  # noqa: BLE001
                    cleanup_errors.append(f"恢复舵机原校准失败：{exc!r}")
            try:
                bus.disconnect()
            except Exception as exc:  # noqa: BLE001
                cleanup_errors.append(f"关闭串口失败：{exc!r}")
        if cleanup_errors:
            raise RuntimeError("；".join(cleanup_errors))


if __name__ == "__main__":
    main()
