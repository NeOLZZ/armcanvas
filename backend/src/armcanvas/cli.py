from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from armcanvas.adapters.base import AdapterEvent
from armcanvas.adapters.mock import MockRobotAdapter
from armcanvas.jobs.process import ManagedSubprocess
from armcanvas.paths import isolated_subprocess_environment
from armcanvas.system.probe import build_doctor_report, write_doctor_report


def _print_check(check: dict[str, object]) -> None:
    symbols = {"pass": "✓", "warning": "!", "fail": "✗", "info": "·"}
    status = str(check["status"])
    print(f"{symbols.get(status, '·')} {check['title']}：{check['summary']}")
    for action in check.get("suggested_actions", []):
        print(f"  建议：{action}")


def doctor_main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="ArmCanvas Phase 0 中文环境体检")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    parser.add_argument("--output", type=Path, help="保存 JSON 报告")
    parser.add_argument("--test-camera", help="显式打开一个摄像头并尝试取帧，例如 /dev/video0")
    args = parser.parse_args(argv)

    report = build_doctor_report(test_camera=args.test_camera)
    if args.output:
        write_doctor_report(args.output, report)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("ArmCanvas 环境体检\n")
        for check in report["checks"]:
            _print_check(check)
        devices = report["devices"]
        print(f"\n发现串口：{len(devices['serial'])} 个；摄像头节点：{len(devices['cameras'])} 个")
        if args.output:
            print(f"报告已保存：{args.output}")

    if any(check["status"] == "fail" for check in report["checks"]):
        raise SystemExit(2)


def mock_flow_main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="运行不接真实硬件的 ArmCanvas 中文 Mock 全流程")
    parser.add_argument("--delay", type=float, default=0.02, help="每一步模拟延迟秒数")
    parser.add_argument("--json", action="store_true", help="每行输出一个 JSON 事件")
    args = parser.parse_args(argv)

    adapter = MockRobotAdapter()

    def show(event: AdapterEvent) -> None:
        if args.json:
            print(json.dumps(event.to_dict(), ensure_ascii=False))
        else:
            print(f"[{event.progress:>3}%] {event.message}")

    events = adapter.run_mockable_workflow(show, delay_s=max(args.delay, 0))
    if not args.json:
        print(f"\nMock 全流程完成，共 {len(events)} 个步骤；未访问任何真实硬件。")


def task_smoke_main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="验证子进程任务可以取消并回收")
    parser.add_argument("--cancel-after", type=float, default=0.3, help="启动后多少秒取消")
    args = parser.parse_args(argv)

    script = (
        "import time; "
        "print('模拟长任务已启动', flush=True); "
        "time.sleep(60)"
    )
    task = ManagedSubprocess(
        (sys.executable, "-c", script),
        env=isolated_subprocess_environment(),
        on_log=lambda line: print(f"任务日志：{line}"),
    )
    started = task.start()
    print(f"任务 {started.task_id} 已启动，PID={started.pid}")
    time.sleep(max(args.cancel_after, 0.05))
    stopped = task.cancel(grace_s=0.5)
    print(f"任务最终状态：{stopped.state}，return_code={stopped.return_code}")
    if stopped.state != "cancelled":
        raise SystemExit(1)


if __name__ == "__main__":
    doctor_main()
