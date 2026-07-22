from __future__ import annotations

import sys
import time

from armcanvas.jobs import ManagedSubprocess


def test_managed_process_completes_successfully() -> None:
    lines: list[str] = []
    task = ManagedSubprocess(
        (sys.executable, "-c", "print('完成', flush=True)"),
        on_log=lines.append,
    )

    task.start()
    result = task.wait(timeout=5)

    assert result.state == "succeeded"
    assert result.return_code == 0
    assert lines == ["完成"]


def test_managed_process_can_cancel_process_group() -> None:
    task = ManagedSubprocess(
        (
            sys.executable,
            "-c",
            "import subprocess,sys,time; "
            "subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)']); "
            "print('ready', flush=True); time.sleep(60)",
        )
    )
    started = task.start()
    time.sleep(0.15)

    result = task.cancel(grace_s=0.2)

    assert started.pid is not None
    assert result.state == "cancelled"
    assert result.return_code is not None


def test_interactive_process_emits_prompt_without_newline_and_accepts_allowlisted_input() -> None:
    lines: list[str] = []
    task = ManagedSubprocess(
        (
            sys.executable,
            "-c",
            "value=input('Press ENTER to continue: '); print('received=' + value, flush=True)",
        ),
        interactive=True,
        on_log=lines.append,
    )
    task.start()
    deadline = time.monotonic() + 3
    while not lines and time.monotonic() < deadline:
        time.sleep(0.02)
    task.send_input("")
    result = task.wait(timeout=3)

    assert result.state == "succeeded"
    assert any("Press ENTER" in line for line in lines)
    assert any("received=" in line for line in lines)
