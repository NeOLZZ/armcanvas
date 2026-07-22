from __future__ import annotations

import os
import threading
import time
import uuid
from collections.abc import Iterator, Mapping
from pathlib import Path


class CameraUnavailableError(RuntimeError):
    pass


class CameraPreviewService:
    """Opens a selected camera only for an explicit probe or preview request."""

    def __init__(self) -> None:
        self._active_paths: dict[str, str] = {}
        self._lock = threading.RLock()

    @staticmethod
    def _resource_key(path: str) -> str:
        if path.startswith("realsense:"):
            return path
        return str(Path(path).resolve(strict=False))

    def _claim(self, path: str, owner: str | None = None) -> str:
        key = self._resource_key(path)
        with self._lock:
            if key in self._active_paths:
                raise CameraUnavailableError("该摄像头正被另一个取帧或预览会话占用")
            token = owner or str(uuid.uuid4())
            self._active_paths[key] = token
            return token

    def _release(self, path: str, owner: str) -> None:
        key = self._resource_key(path)
        with self._lock:
            if self._active_paths.get(key) == owner:
                self._active_paths.pop(key, None)

    def reserve(self, paths: tuple[str, ...], owner: str) -> None:
        claimed: list[str] = []
        try:
            for path in paths:
                self._claim(path, owner)
                claimed.append(path)
        except Exception:
            for path in claimed:
                self._release(path, owner)
            raise

    def release_reservation(self, paths: tuple[str, ...], owner: str) -> None:
        for path in paths:
            self._release(path, owner)

    @classmethod
    def validate_path(cls, path: str) -> None:
        """Validate a configured node without opening or claiming the camera."""

        cls._validate_path(path)

    @classmethod
    def validate_config(cls, config: Mapping[str, object]) -> None:
        backend = str(config.get("backend", "opencv"))
        if backend == "realsense":
            if (
                not config.get("device_id")
                or str(config.get("path")) != f"realsense:{config.get('device_id')}"
            ):
                raise CameraUnavailableError("RealSense 配置缺少有效序列号")
            try:
                import pyrealsense2  # noqa: F401
            except ImportError as exc:
                raise CameraUnavailableError("当前环境未安装 Intel RealSense SDK Python 绑定") from exc
            return
        if backend == "orbbec" and bool(config.get("use_depth")):
            raise CameraUnavailableError("LeRobot v0.6 暂无 Orbbec 深度采集适配器；可改用 RGB/UVC")
        cls._validate_path(str(config["path"]))

    @staticmethod
    def _validate_path(path: str) -> None:
        requested = Path(path)
        allowed_direct = requested.parent == Path("/dev") and requested.name.startswith("video")
        allowed_stable = requested.parent == Path("/dev/v4l/by-id")
        if not (allowed_direct or allowed_stable) or not requested.exists():
            raise CameraUnavailableError("摄像头节点不存在或不是 Linux video 设备")
        try:
            resolved = requested.resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise CameraUnavailableError("摄像头节点在打开前已消失") from exc
        if resolved.parent != Path("/dev") or not resolved.name.startswith("video"):
            raise CameraUnavailableError("稳定链接没有指向 Linux video 设备")
        if not os.access(requested, os.R_OK | os.W_OK):
            raise CameraUnavailableError("当前用户无权访问该摄像头")

    @staticmethod
    def _open(config: Mapping[str, object]):
        try:
            import cv2
        except ImportError as exc:
            raise CameraUnavailableError("当前环境未安装 OpenCV") from exc
        path = str(config["path"])
        CameraPreviewService._validate_path(path)
        capture = None
        try:
            capture = cv2.VideoCapture(path, cv2.CAP_V4L2)
            if not capture.isOpened():
                raise CameraUnavailableError(f"无法打开摄像头 {path}")
            if config.get("fourcc"):
                capture.set(
                    cv2.CAP_PROP_FOURCC,
                    cv2.VideoWriter_fourcc(*str(config["fourcc"])),
                )
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, int(config["width"]))
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, int(config["height"]))
            capture.set(cv2.CAP_PROP_FPS, int(config["fps"]))
        except CameraUnavailableError:
            if capture is not None:
                capture.release()
            raise
        except Exception as exc:  # noqa: BLE001 - normalize OpenCV backend errors
            if capture is not None:
                capture.release()
            raise CameraUnavailableError(f"初始化摄像头 {path} 失败") from exc
        return cv2, capture

    def probe(self, config: Mapping[str, object]) -> dict[str, object]:
        if str(config.get("backend", "opencv")) == "realsense":
            return self._probe_realsense(config)
        path = str(config["path"])
        owner = self._claim(path)
        capture = None
        try:
            cv2, capture = self._open(config)
            try:
                ok, frame = capture.read()
            except Exception as exc:  # noqa: BLE001 - normalize OpenCV backend errors
                raise CameraUnavailableError("读取摄像头画面失败") from exc
            if not ok or frame is None:
                raise CameraUnavailableError("摄像头已打开，但没有读取到画面")
            return {
                "frame_received": True,
                "depth_frame_received": False,
                "backend": str(config.get("backend", "opencv")),
                "dependency_available": True,
                "width": int(frame.shape[1]),
                "height": int(frame.shape[0]),
                "fps": float(capture.get(cv2.CAP_PROP_FPS)),
                "fourcc": self._decode_fourcc(capture.get(cv2.CAP_PROP_FOURCC)),
            }
        finally:
            if capture is not None:
                capture.release()
            self._release(path, owner)

    def _probe_realsense(self, config: Mapping[str, object]) -> dict[str, object]:
        path = str(config["path"])
        owner = self._claim(path)
        pipeline = None
        try:
            try:
                import pyrealsense2 as rs
            except ImportError as exc:
                raise CameraUnavailableError("当前环境未安装 Intel RealSense SDK Python 绑定") from exc
            pipeline = rs.pipeline()
            rs_config = rs.config()
            rs_config.enable_device(str(config["device_id"]))
            rs_config.enable_stream(
                rs.stream.color,
                int(config["width"]),
                int(config["height"]),
                rs.format.bgr8,
                int(config["fps"]),
            )
            if bool(config.get("use_depth")):
                rs_config.enable_stream(
                    rs.stream.depth,
                    int(config["width"]),
                    int(config["height"]),
                    rs.format.z16,
                    int(config["fps"]),
                )
            pipeline.start(rs_config)
            frames = pipeline.wait_for_frames(timeout_ms=5000)
            color = frames.get_color_frame()
            depth = frames.get_depth_frame() if bool(config.get("use_depth")) else None
            if not color:
                raise CameraUnavailableError("RealSense 已打开，但没有读取到彩色画面")
            if bool(config.get("use_depth")) and not depth:
                raise CameraUnavailableError("RealSense 已打开，但没有读取到深度画面")
            return {
                "frame_received": True,
                "depth_frame_received": bool(depth),
                "backend": "realsense",
                "dependency_available": True,
                "width": color.get_width(),
                "height": color.get_height(),
                "fps": float(config["fps"]),
                "fourcc": "RGB8",
            }
        except CameraUnavailableError:
            raise
        except Exception as exc:  # noqa: BLE001 - normalize vendor SDK errors
            raise CameraUnavailableError(
                "RealSense 初始化或取帧失败，请检查序列号、分辨率和 USB 连接"
            ) from exc
        finally:
            if pipeline is not None:
                try:
                    pipeline.stop()
                except Exception:  # noqa: BLE001 - best-effort SDK cleanup
                    pass
            self._release(path, owner)

    @staticmethod
    def _decode_fourcc(value: float) -> str:
        number = int(value)
        return "".join(chr((number >> 8 * index) & 0xFF) for index in range(4)).strip("\x00")

    def mjpeg(self, config: Mapping[str, object]) -> Iterator[bytes]:
        if str(config.get("backend", "opencv")) == "realsense":
            yield from self._mjpeg_realsense(config)
            return
        path = str(config["path"])
        owner = self._claim(path)
        cv2 = capture = None
        try:
            cv2, capture = self._open(config)
            frame_interval = 1 / max(int(config["fps"]), 1)
            while True:
                started = time.monotonic()
                try:
                    ok, frame = capture.read()
                except Exception as exc:  # noqa: BLE001 - stream ends and releases capture
                    raise CameraUnavailableError("读取摄像头预览失败") from exc
                if not ok or frame is None:
                    raise CameraUnavailableError("摄像头预览中断")
                rotation = int(config.get("rotation", 0))
                rotation_codes = {
                    90: cv2.ROTATE_90_CLOCKWISE,
                    180: cv2.ROTATE_180,
                    270: cv2.ROTATE_90_COUNTERCLOCKWISE,
                }
                if rotation in rotation_codes:
                    frame = cv2.rotate(frame, rotation_codes[rotation])
                encoded, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 82])
                if encoded:
                    yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg.tobytes() + b"\r\n"
                time.sleep(max(frame_interval - (time.monotonic() - started), 0))
        finally:
            if capture is not None:
                capture.release()
            self._release(path, owner)

    def _mjpeg_realsense(self, config: Mapping[str, object]) -> Iterator[bytes]:
        path = str(config["path"])
        owner = self._claim(path)
        pipeline = None
        try:
            try:
                import cv2
                import numpy as np
                import pyrealsense2 as rs
            except ImportError as exc:
                raise CameraUnavailableError("RealSense 预览需要 OpenCV、NumPy 和 pyrealsense2") from exc
            pipeline = rs.pipeline()
            rs_config = rs.config()
            rs_config.enable_device(str(config["device_id"]))
            rs_config.enable_stream(
                rs.stream.color,
                int(config["width"]),
                int(config["height"]),
                rs.format.bgr8,
                int(config["fps"]),
            )
            if bool(config.get("use_depth")):
                rs_config.enable_stream(
                    rs.stream.depth,
                    int(config["width"]),
                    int(config["height"]),
                    rs.format.z16,
                    int(config["fps"]),
                )
            pipeline.start(rs_config)
            colorizer = rs.colorizer() if bool(config.get("use_depth")) else None
            while True:
                frames = pipeline.wait_for_frames(timeout_ms=5000)
                color = frames.get_color_frame()
                if not color:
                    raise CameraUnavailableError("RealSense 彩色预览中断")
                frame = np.asanyarray(color.get_data())
                if colorizer is not None:
                    depth = frames.get_depth_frame()
                    if not depth:
                        raise CameraUnavailableError("RealSense 深度预览中断")
                    depth_frame = np.asanyarray(colorizer.colorize(depth).get_data())
                    if depth_frame.shape[:2] != frame.shape[:2]:
                        depth_frame = cv2.resize(depth_frame, (frame.shape[1], frame.shape[0]))
                    frame = np.hstack((frame, depth_frame))
                rotation = int(config.get("rotation", 0))
                rotation_codes = {
                    90: cv2.ROTATE_90_CLOCKWISE,
                    180: cv2.ROTATE_180,
                    270: cv2.ROTATE_90_COUNTERCLOCKWISE,
                }
                if rotation in rotation_codes:
                    frame = cv2.rotate(frame, rotation_codes[rotation])
                encoded, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 82])
                if encoded:
                    yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg.tobytes() + b"\r\n"
        except CameraUnavailableError:
            raise
        except Exception as exc:  # noqa: BLE001 - normalize vendor SDK errors
            raise CameraUnavailableError("RealSense 预览失败") from exc
        finally:
            if pipeline is not None:
                try:
                    pipeline.stop()
                except Exception:  # noqa: BLE001 - best-effort SDK cleanup
                    pass
            self._release(path, owner)
