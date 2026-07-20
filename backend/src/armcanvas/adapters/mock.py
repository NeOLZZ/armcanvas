from __future__ import annotations

import time
from collections.abc import Sequence
from threading import Event

from armcanvas.adapters.base import AdapterEvent, EventCallback


class WorkflowCancelledError(RuntimeError):
    pass


class MockRobotAdapter:
    """无需机械臂即可验证前后端工作流的确定性适配器。"""

    name = "mock-so101"

    _FLOW: tuple[AdapterEvent, ...] = (
        AdapterEvent("environment", 5, "正在检查 Python、LeRobot 与系统工具"),
        AdapterEvent("devices", 15, "已发现模拟 Leader、Follower 和前置相机"),
        AdapterEvent("safety", 25, "已完成模拟供电与工作区安全确认"),
        AdapterEvent("calibrate_leader", 38, "模拟 Leader 校准完成"),
        AdapterEvent("calibrate_follower", 50, "模拟 Follower 校准完成"),
        AdapterEvent("teleoperate", 62, "模拟遥操作连接正常", {"joints": 6}),
        AdapterEvent("record", 75, "模拟采集 3 个 episode", {"episodes": 3}),
        AdapterEvent("review", 82, "模拟数据质检完成", {"accepted": 3, "rejected": 0}),
        AdapterEvent("train", 92, "模拟 ACT 训练完成", {"steps": 200}),
        AdapterEvent("evaluate", 100, "模拟真机评估完成", {"success_rate": 1.0}),
    )

    def capabilities(self) -> dict[str, object]:
        return {
            "adapter": self.name,
            "hardware_access": False,
            "operations": [event.step for event in self._FLOW],
        }

    def run_mockable_workflow(
        self,
        callback: EventCallback,
        cancel_event: Event | None = None,
        delay_s: float = 0.0,
    ) -> Sequence[AdapterEvent]:
        emitted: list[AdapterEvent] = []
        for event in self._FLOW:
            if cancel_event is not None and cancel_event.is_set():
                raise WorkflowCancelledError("Mock 流程已按用户请求取消")
            if delay_s > 0:
                time.sleep(delay_s)
            callback(event)
            emitted.append(event)
        return tuple(emitted)
