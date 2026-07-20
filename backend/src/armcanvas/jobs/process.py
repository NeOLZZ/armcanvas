from __future__ import annotations

import os
import signal
import subprocess
import threading
import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

TaskState = Literal["created", "running", "cancelling", "succeeded", "failed", "cancelled"]
LogCallback = Callable[[str], None]


@dataclass(frozen=True, slots=True)
class TaskSnapshot:
    task_id: str
    state: TaskState
    pid: int | None
    return_code: int | None
    command: tuple[str, ...]
    started_at: float | None
    finished_at: float | None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class ManagedSubprocess:
    """用参数数组和独立进程组执行任务，并负责取消整棵进程树。"""

    def __init__(
        self,
        command: Sequence[str],
        *,
        cwd: Path | None = None,
        env: Mapping[str, str] | None = None,
        on_log: LogCallback | None = None,
    ) -> None:
        if not command or not command[0]:
            raise ValueError("command 不能为空")
        if any("\x00" in item for item in command):
            raise ValueError("命令参数不能包含 NUL 字符")
        self.task_id = str(uuid.uuid4())
        self.command = tuple(command)
        self.cwd = cwd
        self.env = dict(env) if env is not None else None
        self.on_log = on_log
        self._process: subprocess.Popen[str] | None = None
        self._state: TaskState = "created"
        self._started_at: float | None = None
        self._finished_at: float | None = None
        self._lock = threading.RLock()
        self._reader: threading.Thread | None = None

    def start(self) -> TaskSnapshot:
        with self._lock:
            if self._state != "created":
                raise RuntimeError(f"任务当前状态为 {self._state}，不能重复启动")
            self._process = subprocess.Popen(
                self.command,
                cwd=self.cwd,
                env=self.env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                shell=False,
                start_new_session=(os.name != "nt"),
            )
            self._state = "running"
            self._started_at = time.time()
            self._reader = threading.Thread(target=self._drain_output, daemon=True)
            self._reader.start()
            return self.snapshot()

    def _drain_output(self) -> None:
        process = self._process
        if process is None or process.stdout is None:
            return
        for line in process.stdout:
            if self.on_log:
                self.on_log(line.rstrip("\n"))

    def poll(self) -> TaskSnapshot:
        with self._lock:
            self._refresh_state(cancelled=False)
            return self.snapshot()

    def wait(self, timeout: float | None = None) -> TaskSnapshot:
        process = self._require_process()
        process.wait(timeout=timeout)
        if self._reader:
            self._reader.join(timeout=1)
        with self._lock:
            self._refresh_state(cancelled=False)
            return self.snapshot()

    def cancel(self, grace_s: float = 2.0) -> TaskSnapshot:
        process = self._require_process()
        with self._lock:
            if process.poll() is not None:
                self._refresh_state(cancelled=False)
                return self.snapshot()
            self._state = "cancelling"

        self._signal_tree(signal.SIGINT)
        if not self._wait_quietly(grace_s):
            self._signal_tree(signal.SIGTERM)
        if not self._wait_quietly(grace_s):
            self._signal_tree(signal.SIGKILL)
            self._wait_quietly(grace_s)

        if self._reader:
            self._reader.join(timeout=1)
        with self._lock:
            self._refresh_state(cancelled=True)
            return self.snapshot()

    def _wait_quietly(self, timeout: float) -> bool:
        process = self._require_process()
        try:
            process.wait(timeout=max(timeout, 0.01))
            return True
        except subprocess.TimeoutExpired:
            return False

    def _signal_tree(self, sig: signal.Signals) -> None:
        process = self._require_process()
        if process.poll() is not None:
            return
        try:
            if os.name == "nt":
                process.send_signal(sig)
            else:
                os.killpg(process.pid, sig)
        except ProcessLookupError:
            return

    def _refresh_state(self, *, cancelled: bool) -> None:
        process = self._process
        if process is None:
            return
        code = process.poll()
        if code is None:
            return
        if self._finished_at is None:
            self._finished_at = time.time()
        if cancelled or self._state == "cancelling":
            self._state = "cancelled"
        else:
            self._state = "succeeded" if code == 0 else "failed"

    def _require_process(self) -> subprocess.Popen[str]:
        if self._process is None:
            raise RuntimeError("任务尚未启动")
        return self._process

    def snapshot(self) -> TaskSnapshot:
        process = self._process
        return TaskSnapshot(
            task_id=self.task_id,
            state=self._state,
            pid=process.pid if process else None,
            return_code=process.poll() if process else None,
            command=self.command,
            started_at=self._started_at,
            finished_at=self._finished_at,
        )
