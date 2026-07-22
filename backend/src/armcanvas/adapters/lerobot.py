from __future__ import annotations

import shutil
from collections.abc import Sequence
from pathlib import Path

from packaging.version import InvalidVersion, Version

from armcanvas.compat.guard import (
    UnsafeLeRobotInstallationError,
    assert_safe_lerobot_installation,
)
from armcanvas.compat.probe import (
    CLI_CAPABILITIES,
    SUPPORTED_MAX,
    SUPPORTED_MIN,
    LeRobotCapabilityProbe,
)
from armcanvas.paths import default_forbidden_lerobot_roots


class UnsupportedOperationError(ValueError):
    pass


class UnsupportedLeRobotInstallationError(RuntimeError):
    pass


class LeRobotAdapter:
    """LeRobot v0.6 白名单命令构建器。

    只生成结构化参数数组，永远不通过 shell 字符串执行。Phase 2 的 SO-101
    适配器在此白名单之上组装舵机初始化和校准命令。
    """

    name = "lerobot-v0.6"

    def __init__(self) -> None:
        self._commands = {code: command for code, _name, command in CLI_CAPABILITIES}

    def capabilities(self) -> dict[str, object]:
        return LeRobotCapabilityProbe().run().to_dict()

    @staticmethod
    def assert_compatible_installation() -> None:
        installation = assert_safe_lerobot_installation()
        if not installation.installed or not installation.version:
            raise UnsupportedLeRobotInstallationError("当前环境没有安装 LeRobot")
        try:
            version = Version(installation.version)
        except InvalidVersion as exc:
            raise UnsupportedLeRobotInstallationError(
                f"无法识别 LeRobot 版本：{installation.version}"
            ) from exc
        if not SUPPORTED_MIN <= version < SUPPORTED_MAX:
            raise UnsupportedLeRobotInstallationError(
                f"当前 LeRobot {installation.version} 不受支持，需要 >=0.6.0,<0.7.0"
            )

    def build_command(self, operation: str, arguments: Sequence[str] = ()) -> tuple[str, ...]:
        if operation not in self._commands:
            allowed = "、".join(sorted(self._commands))
            raise UnsupportedOperationError(f"不支持的操作 {operation!r}；允许值：{allowed}")
        if any("\x00" in item for item in arguments):
            raise ValueError("参数不能包含 NUL 字符")
        self.assert_compatible_installation()
        executable = shutil.which(self._commands[operation])
        if executable is None:
            raise FileNotFoundError(f"未找到 LeRobot 命令：{self._commands[operation]}")
        resolved = Path(executable).resolve(strict=False)
        for root in default_forbidden_lerobot_roots():
            try:
                resolved.relative_to(root)
            except ValueError:
                continue
            raise UnsafeLeRobotInstallationError(
                f"ArmCanvas 拒绝执行来自已有 LeRobot 源码目录的命令：{resolved}"
            )
        return (str(resolved), *tuple(arguments))
