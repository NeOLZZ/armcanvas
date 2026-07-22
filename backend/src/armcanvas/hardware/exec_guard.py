from __future__ import annotations

import ctypes
import os
import signal
import sys
from pathlib import Path


def _install_linux_parent_death_signal(parent_pid: int) -> None:
    if sys.platform != "linux":
        return
    libc = ctypes.CDLL(None, use_errno=True)
    pr_set_pdeathsig = 1
    if libc.prctl(pr_set_pdeathsig, signal.SIGINT) != 0:
        error_number = ctypes.get_errno()
        raise OSError(error_number, os.strerror(error_number))
    # The parent may have exited between getppid() and prctl().
    if os.getppid() != parent_pid:
        os.kill(os.getpid(), signal.SIGINT)


def main() -> None:
    command = sys.argv[2:] if len(sys.argv) > 1 and sys.argv[1] == "--" else []
    if not command or not Path(command[0]).is_absolute():
        raise SystemExit("受监管硬件命令缺少绝对可执行文件路径")
    parent_pid = os.getppid()
    _install_linux_parent_death_signal(parent_pid)
    os.execve(command[0], command, os.environ.copy())


if __name__ == "__main__":
    main()
