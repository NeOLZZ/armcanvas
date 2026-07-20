from __future__ import annotations

import importlib.util
import shutil
from dataclasses import asdict, dataclass

from packaging.version import InvalidVersion, Version

from armcanvas.compat.guard import assert_safe_lerobot_installation

SUPPORTED_MIN = Version("0.6.0")
SUPPORTED_MAX = Version("0.7.0")


@dataclass(frozen=True, slots=True)
class Capability:
    code: str
    name: str
    available: bool
    integration: str
    command: str | None = None
    module: str | None = None
    reason: str | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class CapabilityReport:
    installed: bool
    safe_source: bool
    version: str | None
    compatible: bool
    origin: str | None
    capabilities: tuple[Capability, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "installed": self.installed,
            "safe_source": self.safe_source,
            "version": self.version,
            "compatible": self.compatible,
            "origin": self.origin,
            "capabilities": [item.to_dict() for item in self.capabilities],
        }


CLI_CAPABILITIES: tuple[tuple[str, str, str], ...] = (
    ("find_port", "串口识别", "lerobot-find-port"),
    ("find_cameras", "相机识别", "lerobot-find-cameras"),
    ("setup_motors", "舵机初始化", "lerobot-setup-motors"),
    ("calibrate", "整臂校准", "lerobot-calibrate"),
    ("teleoperate", "遥操作", "lerobot-teleoperate"),
    ("record", "数据采集", "lerobot-record"),
    ("replay", "数据回放", "lerobot-replay"),
    ("train", "模型训练", "lerobot-train"),
    ("evaluate", "策略评估", "lerobot-eval"),
    ("dataset_visualize", "数据集可视化", "lerobot-dataset-viz"),
    ("dataset_edit", "数据集编辑", "lerobot-edit-dataset"),
    ("rollout", "真机推理/评估回合", "lerobot-rollout"),
)

PYTHON_API_CAPABILITIES: tuple[tuple[str, str, str], ...] = (
    ("robot_api", "机器人 Python API", "lerobot.robots"),
    ("teleoperator_api", "遥操作设备 Python API", "lerobot.teleoperators"),
    ("camera_api", "相机 Python API", "lerobot.cameras"),
    ("dataset_api", "数据集 Python API", "lerobot.datasets.lerobot_dataset"),
)


class LeRobotCapabilityProbe:
    """只读取安装元数据和入口，不连接任何真实硬件。"""

    def run(self) -> CapabilityReport:
        installation = assert_safe_lerobot_installation()
        if not installation.installed:
            return CapabilityReport(False, True, None, False, None, ())

        compatible = False
        if installation.version:
            try:
                parsed = Version(installation.version)
                compatible = SUPPORTED_MIN <= parsed < SUPPORTED_MAX
            except InvalidVersion:
                compatible = False

        capabilities: list[Capability] = []
        for code, name, command in CLI_CAPABILITIES:
            resolved = shutil.which(command)
            capabilities.append(
                Capability(
                    code=code,
                    name=name,
                    available=resolved is not None,
                    integration="cli",
                    command=resolved,
                    reason=None if resolved else f"未找到命令 {command}",
                )
            )

        for code, name, module in PYTHON_API_CAPABILITIES:
            try:
                available = importlib.util.find_spec(module) is not None
            except (ImportError, AttributeError, ValueError):
                available = False
            capabilities.append(
                Capability(
                    code=code,
                    name=name,
                    available=available,
                    integration="python_api",
                    module=module,
                    reason=None if available else f"未找到模块 {module}",
                )
            )

        return CapabilityReport(
            installed=True,
            safe_source=installation.safe,
            version=installation.version,
            compatible=compatible,
            origin=str(installation.origin) if installation.origin else None,
            capabilities=tuple(capabilities),
        )
