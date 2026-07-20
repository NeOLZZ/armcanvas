from __future__ import annotations

import threading
import time
from dataclasses import dataclass

from armcanvas.adapters.base import AdapterEvent
from armcanvas.adapters.mock import MockRobotAdapter, WorkflowCancelledError
from armcanvas.domain.jobs import TERMINAL_JOB_STATES, JobNotFoundError
from armcanvas.persistence.repository import JobRepository


@dataclass(slots=True)
class _RunningJob:
    thread: threading.Thread
    cancel_event: threading.Event


class JobCoordinator:
    """执行持久化 Mock 任务；真实硬件执行器将在后续阶段注册。"""

    def __init__(self, repository: JobRepository) -> None:
        self.repository = repository
        self._jobs: dict[str, _RunningJob] = {}
        self._lock = threading.RLock()
        self._shutting_down = threading.Event()

    def create_mock_job(self, *, title: str, step_delay_ms: int) -> dict[str, object]:
        delay_ms = min(max(step_delay_ms, 25), 2000)
        job = self.repository.create_job(
            kind="mock_full_workflow",
            title=title,
            resource_keys=("mock:so101",),
            parameters={"step_delay_ms": delay_ms, "hardware_access": False},
        )
        job_id = str(job["id"])
        cancel_event = threading.Event()
        thread = threading.Thread(
            target=self._run_mock,
            args=(job_id, delay_ms / 1000, cancel_event),
            name=f"armcanvas-job-{job_id[:8]}",
            daemon=True,
        )
        with self._lock:
            self._jobs[job_id] = _RunningJob(thread, cancel_event)
        thread.start()
        return job

    def _run_mock(self, job_id: str, delay_s: float, cancel_event: threading.Event) -> None:
        try:
            self.repository.transition(
                job_id,
                "preparing",
                message="正在准备隔离的 Mock Robot",
                progress=1,
            )
            if cancel_event.wait(min(delay_s, 0.2)):
                raise WorkflowCancelledError("任务在准备阶段取消")
            self.repository.transition(
                job_id,
                "running",
                message="Mock Robot 已就绪，开始运行中文教学流程",
                progress=2,
            )

            def record(event: AdapterEvent) -> None:
                if cancel_event.is_set():
                    raise WorkflowCancelledError("Mock 流程已按用户请求取消")
                self.repository.transition(
                    job_id,
                    "running",
                    message=event.message,
                    progress=event.progress,
                    event_kind="progress",
                    payload={"step": event.step, **(event.payload or {})},
                )

            MockRobotAdapter().run_mockable_workflow(
                record,
                cancel_event=cancel_event,
                delay_s=delay_s,
            )
            self.repository.transition(
                job_id,
                "finalizing",
                message="正在保存运行摘要并释放模拟资源",
                progress=100,
            )
            time.sleep(min(delay_s, 0.1))
            self.repository.transition(
                job_id,
                "succeeded",
                message="Mock 全流程已完成，没有访问真实硬件",
                progress=100,
                payload={"hardware_access": False},
            )
        except WorkflowCancelledError:
            state = "interrupted" if self._shutting_down.is_set() else "cancelled"
            message = (
                "后端停止时任务仍在运行，已安全标记为中断"
                if state == "interrupted"
                else "Mock 任务已按用户请求停止"
            )
            try:
                snapshot = self.repository.get_job(job_id)
                if snapshot["state"] not in TERMINAL_JOB_STATES:
                    self.repository.transition(
                        job_id,
                        state,
                        message=message,
                        progress=int(snapshot["progress"]),
                        level="warning",
                    )
            except JobNotFoundError:
                pass
        except Exception as exc:  # noqa: BLE001 - 后台线程必须把异常收敛到持久化状态
            try:
                snapshot = self.repository.get_job(job_id)
                if snapshot["state"] not in TERMINAL_JOB_STATES:
                    self.repository.transition(
                        job_id,
                        "failed",
                        message="Mock 任务执行失败，请查看任务日志",
                        progress=int(snapshot["progress"]),
                        level="error",
                        error_code="mock_job_failed",
                        error_message=repr(exc),
                    )
            except JobNotFoundError:
                pass
        finally:
            self.repository.release_resources(job_id)
            with self._lock:
                self._jobs.pop(job_id, None)

    def request_cancel(self, job_id: str) -> dict[str, object]:
        snapshot = self.repository.request_cancel(job_id)
        with self._lock:
            running = self._jobs.get(job_id)
        if running is not None:
            running.cancel_event.set()
        return snapshot

    def shutdown(self, *, timeout_s: float = 3.0) -> None:
        self._shutting_down.set()
        with self._lock:
            running = tuple(self._jobs.values())
        for item in running:
            item.cancel_event.set()
        deadline = time.monotonic() + max(timeout_s, 0.1)
        for item in running:
            item.thread.join(timeout=max(0, deadline - time.monotonic()))

    def is_running(self, job_id: str) -> bool:
        with self._lock:
            item = self._jobs.get(job_id)
            return bool(item and item.thread.is_alive())
