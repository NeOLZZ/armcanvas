from __future__ import annotations

import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any


def _read(path: str) -> str | None:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip("\x00\n ")
    except OSError:
        return None


def _os_release() -> dict[str, str]:
    values: dict[str, str] = {}
    raw = _read("/etc/os-release") or ""
    for line in raw.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values[key] = value.strip().strip('"')
    return values


def platform_report() -> dict[str, Any]:
    os_release = _os_release()
    model = _read("/proc/device-tree/model")
    tegra_release = _read("/etc/nv_tegra_release")
    is_jetson = bool(tegra_release or (model and "jetson" in model.lower()))
    blockers: list[str] = []
    warnings: list[str] = []
    if platform.system() != "Linux":
        blockers.append("真实硬件模式当前只支持 Linux")
    if is_jetson and platform.machine() not in {"aarch64", "arm64"}:
        warnings.append("检测到 Jetson 标识，但 CPU 架构不是 aarch64")
    if is_jetson and shutil.which("nvidia-smi") is None:
        warnings.append("Jetson 通常不提供完整 nvidia-smi；请用 jtop/tegrastats 检查资源")
    if platform.system() == "Linux" and platform.machine() in {"x86_64", "amd64"}:
        support_level = "supported_x86_64"
    elif is_jetson:
        support_level = "documented_unverified"
    else:
        support_level = "unsupported"
        blockers.append("当前平台不在 ArmCanvas 真实硬件支持范围内")
    return {
        "system": platform.system(),
        "architecture": platform.machine(),
        "kernel": platform.release(),
        "distribution": os_release.get("PRETTY_NAME", platform.platform()),
        "is_jetson": is_jetson,
        "device_model": model,
        "tegra_release": tegra_release,
        "support_level": support_level,
        "blockers": blockers,
        "warnings": warnings,
        "guide": "docs/platforms/jetson.md" if is_jetson else "README.md",
    }


def _usb_tree() -> str | None:
    executable = shutil.which("lsusb")
    if not executable:
        return None
    try:
        result = subprocess.run((executable, "-t"), capture_output=True, text=True, check=False, timeout=5)
        return result.stdout.strip() or None
    except (OSError, subprocess.TimeoutExpired):
        return None


def _estimated_mbps(camera: dict[str, Any]) -> float:
    pixels_per_second = (
        int(camera.get("width", 640)) * int(camera.get("height", 480)) * int(camera.get("fps", 30))
    )
    if camera.get("backend") == "realsense":
        bits_per_pixel = 40 if camera.get("use_depth") else 24
    elif str(camera.get("fourcc") or "").upper() == "MJPG":
        bits_per_pixel = 4
    else:
        bits_per_pixel = 16
    return round(pixels_per_second * bits_per_pixel / 1_000_000, 1)


def usb_report(cameras: list[dict[str, Any]]) -> dict[str, Any]:
    raw_memory = _read("/sys/module/usbcore/parameters/usbfs_memory_mb")
    try:
        memory_mb = int(raw_memory) if raw_memory is not None else None
    except ValueError:
        memory_mb = None
    estimates = [
        {
            "id": camera.get("id"),
            "name": camera.get("name"),
            "backend": camera.get("backend", "opencv"),
            "estimated_mbps": _estimated_mbps(camera),
        }
        for camera in cameras
    ]
    total = round(sum(item["estimated_mbps"] for item in estimates), 1)
    warnings: list[str] = []
    if memory_mb is None:
        warnings.append("无法读取 usbfs_memory_mb；相机超时时请检查内核 USBFS 配置")
    elif memory_mb < 256 and (any(camera.get("use_depth") for camera in cameras) or total > 400):
        warnings.append("高带宽相机已配置，建议将 usbfs_memory_mb 提高到至少 256")
    if total > 3200:
        warnings.append("配置的理论总带宽接近 USB 3.x 单控制器上限，请拆分到不同根控制器")
    elif total > 400:
        warnings.append("配置可能超过 USB 2.0 实际带宽，请确认相机连接到 USB 3.x")
    return {
        "usbfs_memory_mb": memory_mb,
        "recommended_usbfs_memory_mb": 256,
        "configured_cameras": estimates,
        "estimated_total_mbps": total,
        "estimate_note": "仅用于采集前风险提示，真实带宽取决于编码、深度格式和 USB 拓扑。",
        "topology": _usb_tree(),
        "warnings": warnings,
    }
