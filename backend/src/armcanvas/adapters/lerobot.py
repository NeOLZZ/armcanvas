from __future__ import annotations

import shutil
from collections.abc import Sequence
from pathlib import Path

from armcanvas.compat.probe import CLI_CAPABILITIES, LeRobotCapabilityProbe


class UnsupportedOperationError(ValueError):
    pass


class LeRobotAdapter:
    """LeRobot v0.6 兼容层的 Phase 0 最小实现。

    本类只生成经过白名单约束的参数数组。真实硬件调用在后续阶段接入，
    且永远不会通过 shell 字符串执行。
    """

    name = "lerobot-v0.6"

    def __init__(self) -> None:
        self._commands = {code: command for code, _name, command in CLI_CAPABILITIES}

    def capabilities(self) -> dict[str, object]:
        return LeRobotCapabilityProbe().run().to_dict()

    def build_command(self, operation: str, arguments: Sequence[str] = ()) -> tuple[str, ...]:
        if operation not in self._commands:
            allowed = "、".join(sorted(self._commands))
            raise UnsupportedOperationError(f"不支持的操作 {operation!r}；允许值：{allowed}")
        executable = shutil.which(self._commands[operation])
        if executable is None:
            raise FileNotFoundError(f"未找到 LeRobot 命令：{self._commands[operation]}")
        if any("\x00" in item for item in arguments):
            raise ValueError("参数不能包含 NUL 字符")
        return (str(Path(executable).resolve(strict=False)), *tuple(arguments))
