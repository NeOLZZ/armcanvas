from __future__ import annotations

from typing import Literal

type JobState = Literal[
    "queued",
    "preparing",
    "waiting_for_user",
    "running",
    "finalizing",
    "succeeded",
    "failed",
    "cancelled",
    "interrupted",
]

ACTIVE_JOB_STATES: frozenset[JobState] = frozenset(
    {"queued", "preparing", "waiting_for_user", "running", "finalizing"}
)
TERMINAL_JOB_STATES: frozenset[JobState] = frozenset({"succeeded", "failed", "cancelled", "interrupted"})

ALLOWED_TRANSITIONS: dict[JobState, frozenset[JobState]] = {
    "queued": frozenset({"preparing", "cancelled", "failed", "interrupted"}),
    "preparing": frozenset({"waiting_for_user", "running", "cancelled", "failed", "interrupted"}),
    "waiting_for_user": frozenset({"running", "finalizing", "cancelled", "failed", "interrupted"}),
    "running": frozenset({"running", "waiting_for_user", "finalizing", "cancelled", "failed", "interrupted"}),
    "finalizing": frozenset({"succeeded", "failed", "cancelled", "interrupted"}),
    "succeeded": frozenset(),
    "failed": frozenset(),
    "cancelled": frozenset(),
    "interrupted": frozenset(),
}


class InvalidJobTransitionError(RuntimeError):
    pass


class JobNotFoundError(LookupError):
    pass


class ResourceBusyError(RuntimeError):
    def __init__(self, resource_key: str, holder_job_id: str) -> None:
        super().__init__(f"资源 {resource_key} 正被任务 {holder_job_id} 使用")
        self.resource_key = resource_key
        self.holder_job_id = holder_job_id
