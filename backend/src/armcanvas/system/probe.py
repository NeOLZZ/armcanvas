from __future__ import annotations

import importlib.metadata
import json
import platform
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from armcanvas.compat.guard import UnsafeLeRobotInstallationError, inspect_lerobot_installation
from armcanvas.compat.probe import LeRobotCapabilityProbe
from armcanvas.devices.probe import DeviceProbe
from armcanvas.models import CheckResult
from armcanvas.paths import AppPaths


def _command_version(command: str, arguments: tuple[str, ...] = ("--version",)) -> str | None:
    executable = shutil.which(command)
    if executable is None:
        return None
    try:
        result = subprocess.run(
            (executable, *arguments),
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    output = (result.stdout or result.stderr).strip().splitlines()
    return output[0] if output else None


def _python_check() -> CheckResult:
    version = platform.python_version()
    supported = sys.version_info >= (3, 12)
    return CheckResult(
        code="python.version",
        title="Python 版本",
        status="pass" if supported else "fail",
        summary=f"当前 Python {version}" + ("，满足要求" if supported else "，需要 Python 3.12 或更新版本"),
        details={"version": version, "executable": sys.executable},
        suggested_actions=() if supported else ("创建 Python 3.12 的 ArmCanvas 专属环境",),
    )


def _tool_check(command: str, title: str, required: bool) -> CheckResult:
    executable = shutil.which(command)
    version = _command_version(command) if executable else None
    if executable:
        return CheckResult(
            code=f"tool.{command}",
            title=title,
            status="pass",
            summary=f"已找到 {title}",
            details={"path": executable, "version": version},
        )
    return CheckResult(
        code=f"tool.{command}",
        title=title,
        status="fail" if required else "warning",
        summary=f"未找到 {title}",
        suggested_actions=(f"安装 {title} 并确认 {command} 位于 PATH",),
    )


def _disk_check(paths: AppPaths) -> CheckResult:
    anchor = paths.data.parent
    anchor.mkdir(parents=True, exist_ok=True)
    usage = shutil.disk_usage(anchor)
    free_gib = usage.free / (1024**3)
    status = "pass" if free_gib >= 20 else "warning"
    return CheckResult(
        code="storage.free_space",
        title="可用磁盘空间",
        status=status,
        summary=f"ArmCanvas 数据盘剩余 {free_gib:.1f} GiB",
        details={"path": str(anchor), "free_bytes": usage.free, "total_bytes": usage.total},
        suggested_actions=() if status == "pass" else ("训练和视频会占用大量空间，建议至少预留 20 GiB",),
    )


def _gpu_check() -> CheckResult:
    executable = shutil.which("nvidia-smi")
    if executable is None:
        return CheckResult(
            code="gpu.nvidia",
            title="NVIDIA GPU",
            status="warning",
            summary="未找到 nvidia-smi；仍可体验 Mock 和 CPU 功能",
        )
    try:
        result = subprocess.run(
            (
                executable,
                "--query-gpu=name,driver_version,memory.total",
                "--format=csv,noheader,nounits",
            ),
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
        )
        lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    except (OSError, subprocess.TimeoutExpired):
        lines = []
    return CheckResult(
        code="gpu.nvidia",
        title="NVIDIA GPU",
        status="pass" if lines else "warning",
        summary="已检测到 NVIDIA GPU" if lines else "nvidia-smi 无法返回 GPU 信息",
        details={"devices": lines},
    )


def _torch_check() -> CheckResult:
    try:
        version = importlib.metadata.version("torch")
    except importlib.metadata.PackageNotFoundError:
        return CheckResult(
            code="python.torch",
            title="PyTorch/CUDA",
            status="warning",
            summary="当前环境未安装 PyTorch",
        )
    try:
        import torch

        cuda_available = bool(torch.cuda.is_available())
        cuda_version = torch.version.cuda
        device = torch.cuda.get_device_name(0) if cuda_available else None
    except Exception as exc:  # noqa: BLE001 - 诊断必须收敛为结果
        return CheckResult(
            code="python.torch",
            title="PyTorch/CUDA",
            status="fail",
            summary="PyTorch 已安装但导入失败",
            details={"version": version, "error": repr(exc)},
        )
    return CheckResult(
        code="python.torch",
        title="PyTorch/CUDA",
        status="pass" if cuda_available else "warning",
        summary=(
            f"PyTorch {version} 可使用 CUDA"
            if cuda_available
            else f"PyTorch {version} 当前无法使用 CUDA"
        ),
        details={
            "version": version,
            "cuda_available": cuda_available,
            "cuda_version": cuda_version,
            "gpu": device,
        },
        suggested_actions=() if cuda_available else ("Mock 和部分 CPU 功能可运行；本地训练前需修复 CUDA",),
    )


def _lerobot_check() -> tuple[CheckResult, dict[str, object] | None]:
    installation = inspect_lerobot_installation()
    if not installation.installed:
        return (
            CheckResult(
                code="lerobot.installation",
                title="LeRobot",
                status="warning",
                summary="当前环境未安装 LeRobot；Mock 流程仍可运行",
                suggested_actions=("安装 backend[lerobot] 以启用真实能力探针",),
            ),
            None,
        )
    if not installation.safe:
        return (
            CheckResult(
                code="lerobot.installation",
                title="LeRobot",
                status="fail",
                summary="LeRobot 来自禁止的本地源码目录",
                details={"violations": list(installation.violations)},
                suggested_actions=("激活 ArmCanvas 专属环境并重新安装官方 LeRobot v0.6.0",),
            ),
            None,
        )
    try:
        report = LeRobotCapabilityProbe().run()
    except UnsafeLeRobotInstallationError as exc:
        return (
            CheckResult("lerobot.installation", "LeRobot", "fail", str(exc)),
            None,
        )
    return (
        CheckResult(
            code="lerobot.installation",
            title="LeRobot",
            status="pass" if report.compatible else "warning",
            summary=(
                f"LeRobot {report.version} 来源安全且版本兼容"
                if report.compatible
                else f"LeRobot {report.version} 来源安全，但不在已验证的 0.6.x 范围"
            ),
            details={"origin": report.origin, "version": report.version},
        ),
        report.to_dict(),
    )


def build_doctor_report(test_camera: str | None = None) -> dict[str, object]:
    paths = AppPaths.from_environment()
    device_probe = DeviceProbe()
    lerobot_check, capabilities = _lerobot_check()
    checks = [
        _python_check(),
        _tool_check("git", "Git", required=True),
        _tool_check("ffmpeg", "FFmpeg", required=False),
        _gpu_check(),
        _torch_check(),
        _disk_check(paths),
        lerobot_check,
    ]

    serial = device_probe.serial_ports()
    cameras = device_probe.cameras()
    inaccessible_serial = [item.path for item in serial if not item.accessible]
    checks.append(
        CheckResult(
            code="devices.serial_permissions",
            title="串口权限",
            status="warning" if inaccessible_serial else "pass",
            summary=(
                f"有 {len(inaccessible_serial)} 个串口当前不可读写"
                if inaccessible_serial
                else f"已枚举 {len(serial)} 个串口，权限检查通过"
            ),
            details={"inaccessible": inaccessible_serial},
            suggested_actions=("将当前用户加入 dialout 组，重新登录后再试",) if inaccessible_serial else (),
        )
    )

    camera_test = device_probe.test_opencv_camera(test_camera) if test_camera else None
    return {
        "schema_version": 1,
        "generated_at": datetime.now(UTC).isoformat(),
        "system": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "python": platform.python_version(),
        },
        "paths": {
            "data": str(paths.data),
            "cache": str(paths.cache),
            "config": str(paths.config),
        },
        "checks": [check.to_dict() for check in checks],
        "devices": {
            "serial": [item.to_dict() for item in serial],
            "cameras": [item.to_dict() for item in cameras],
            "camera_test": camera_test,
        },
        "lerobot_capabilities": capabilities,
    }


def write_doctor_report(path: Path, report: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
