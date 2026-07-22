from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path


def supervised_hardware_command(command: Sequence[str]) -> tuple[str, ...]:
    if not command or not Path(command[0]).is_absolute():
        raise ValueError("真实硬件命令必须使用绝对可执行文件路径")
    return (
        str(Path(sys.executable).resolve(strict=False)),
        "-m",
        "armcanvas.hardware.exec_guard",
        "--",
        *command,
    )
