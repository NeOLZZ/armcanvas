from __future__ import annotations

import glob
import os
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class SerialDevice:
    path: str
    accessible: bool
    description: str | None = None
    hardware_id: str | None = None
    serial_number: str | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class CameraDevice:
    path: str
    name: str
    accessible: bool
    stable_path: str | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class DeviceProbe:
    """枚举设备时不打开串口、不占用摄像头。"""

    @staticmethod
    def _is_external_serial_port(path: str, vendor_id: int | None) -> bool:
        return vendor_id is not None or path.startswith(("/dev/ttyACM", "/dev/ttyUSB", "/dev/cu."))

    def serial_ports(self) -> tuple[SerialDevice, ...]:
        try:
            from serial.tools import list_ports
        except ImportError:
            candidates = sorted(set(glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*")))
            return tuple(
                SerialDevice(path=item, accessible=os.access(item, os.R_OK | os.W_OK)) for item in candidates
            )

        devices = []
        for port in list_ports.comports():
            # Linux 会把大量板载 ttyS* 也列出来。它们通常不是 LeRobot
            # 使用的 USB 控制板，展示给新手只会制造噪声。
            is_usb_serial = self._is_external_serial_port(port.device, port.vid)
            if not is_usb_serial:
                continue
            devices.append(
                SerialDevice(
                    path=port.device,
                    accessible=os.access(port.device, os.R_OK | os.W_OK),
                    description=port.description,
                    hardware_id=port.hwid,
                    serial_number=port.serial_number,
                )
            )
        return tuple(sorted(devices, key=lambda item: item.path))

    def cameras(self) -> tuple[CameraDevice, ...]:
        stable_by_device: dict[str, str] = {}
        for link_name in sorted(glob.glob("/dev/v4l/by-id/*")):
            link = Path(link_name)
            try:
                target = str(link.resolve(strict=True))
            except (OSError, RuntimeError):
                continue
            stable_by_device.setdefault(target, link_name)
        devices: list[CameraDevice] = []
        for item in sorted(glob.glob("/dev/video*")):
            path = Path(item)
            name_path = Path("/sys/class/video4linux") / path.name / "name"
            try:
                name = name_path.read_text(encoding="utf-8").strip()
            except OSError:
                name = path.name
            devices.append(
                CameraDevice(
                    item,
                    name,
                    os.access(item, os.R_OK | os.W_OK),
                    stable_path=stable_by_device.get(str(path.resolve(strict=False))),
                )
            )
        return tuple(devices)

    def test_opencv_camera(self, path: str, timeout_frames: int = 5) -> dict[str, object]:
        """显式打开指定摄像头并尝试取帧；不会在普通 doctor 中自动调用。"""

        if not Path(path).exists():
            raise FileNotFoundError(f"摄像头不存在：{path}")
        try:
            import cv2
        except ImportError as exc:
            raise RuntimeError("未安装 OpenCV，请安装 backend[hardware]") from exc

        capture = cv2.VideoCapture(path)
        try:
            if not capture.isOpened():
                return {"path": path, "opened": False, "frame_received": False}
            received = False
            shape: tuple[int, ...] | None = None
            for _ in range(max(timeout_frames, 1)):
                ok, frame = capture.read()
                if ok and frame is not None:
                    received = True
                    shape = tuple(int(value) for value in frame.shape)
                    break
            return {
                "path": path,
                "opened": True,
                "frame_received": received,
                "shape": shape,
            }
        finally:
            capture.release()
