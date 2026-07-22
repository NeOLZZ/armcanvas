from __future__ import annotations

import importlib.util
from typing import Any

from armcanvas.devices.probe import DeviceProbe


def _available(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def _realsense_devices() -> tuple[list[dict[str, Any]], str | None]:
    if not _available("pyrealsense2"):
        return [], "未安装 pyrealsense2；请按 RealSense 文档安装与当前平台匹配的 SDK"
    try:
        import pyrealsense2 as rs

        devices = []
        for device in rs.context().query_devices():
            serial = device.get_info(rs.camera_info.serial_number)
            name = device.get_info(rs.camera_info.name)
            firmware = (
                device.get_info(rs.camera_info.firmware_version)
                if device.supports(rs.camera_info.firmware_version)
                else None
            )
            devices.append(
                {
                    "backend": "realsense",
                    "device_id": serial,
                    "path": f"realsense:{serial}",
                    "name": name,
                    "firmware": firmware,
                    "supports_depth": True,
                    "accessible": True,
                }
            )
        return devices, None
    except Exception as exc:  # noqa: BLE001 - vendor SDK discovery becomes a diagnostic
        return [], f"RealSense SDK 枚举失败：{type(exc).__name__}"


def camera_backend_report() -> dict[str, Any]:
    uvc = [device.to_dict() for device in DeviceProbe().cameras()]
    realsense, realsense_error = _realsense_devices()
    realsense_dependency = _available("pyrealsense2") and not bool(
        realsense_error and realsense_error.startswith("RealSense SDK 枚举失败")
    )
    orbbec_uvc = [
        {
            "backend": "orbbec",
            "device_id": device.get("stable_path") or device["path"],
            "path": device.get("stable_path") or device["path"],
            "name": device["name"],
            "firmware": None,
            "supports_depth": False,
            "accessible": device["accessible"],
        }
        for device in uvc
        if any(token in str(device["name"]).lower() for token in ("orbbec", "astra", "gemini"))
    ]
    return {
        "backends": [
            {
                "id": "opencv",
                "title": "普通 USB / OpenCV",
                "dependency_available": _available("cv2"),
                "supports_rgb": True,
                "supports_depth": False,
                "recording_support": "full",
                "note": "通过 Linux V4L2 视频节点采集彩色画面。",
            },
            {
                "id": "realsense",
                "title": "Intel RealSense",
                "dependency_available": realsense_dependency,
                "supports_rgb": True,
                "supports_depth": True,
                "recording_support": "full",
                "note": realsense_error or "由 LeRobot v0.6 intelrealsense 后端按序列号接入。",
            },
            {
                "id": "orbbec",
                "title": "Orbbec",
                "dependency_available": _available("pyorbbecsdk") or bool(orbbec_uvc),
                "supports_rgb": True,
                "supports_depth": False,
                "recording_support": "rgb_only",
                "note": "LeRobot v0.6 未提供 Orbbec 原生深度适配器；当前仅支持 UVC 彩色流。",
            },
        ],
        "devices": [
            *[
                {
                    "backend": "opencv",
                    "device_id": device.get("stable_path") or device["path"],
                    "path": device.get("stable_path") or device["path"],
                    "name": device["name"],
                    "firmware": None,
                    "supports_depth": False,
                    "accessible": device["accessible"],
                }
                for device in uvc
            ],
            *realsense,
            *orbbec_uvc,
        ],
    }
