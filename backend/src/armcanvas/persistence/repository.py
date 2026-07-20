from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, desc, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.attributes import set_committed_value

from armcanvas.domain.jobs import (
    ACTIVE_JOB_STATES,
    ALLOWED_TRANSITIONS,
    TERMINAL_JOB_STATES,
    InvalidJobTransitionError,
    JobNotFoundError,
    JobState,
    ResourceBusyError,
)
from armcanvas.persistence.database import Database
from armcanvas.persistence.log_store import JobLogStore
from armcanvas.persistence.models import JobEventModel, JobModel, ResourceLockModel


def _now() -> datetime:
    return datetime.now(UTC)


def _loads(raw: str) -> object:
    return json.loads(raw)


class JobRepository:
    def __init__(self, database: Database, logs: JobLogStore) -> None:
        self.database = database
        self.logs = logs

    @staticmethod
    def _job_dict(job: JobModel) -> dict[str, object]:
        return {
            "id": job.id,
            "kind": job.kind,
            "title": job.title,
            "state": job.state,
            "progress": job.progress,
            "message": job.message,
            "resource_keys": _loads(job.resource_keys_json),
            "parameters": _loads(job.parameters_json),
            "log_path": job.log_path,
            "last_event_sequence": job.event_sequence,
            "cancel_requested": job.cancel_requested,
            "error_code": job.error_code,
            "error_message": job.error_message,
            "created_at": job.created_at,
            "updated_at": job.updated_at,
            "started_at": job.started_at,
            "finished_at": job.finished_at,
        }

    @staticmethod
    def _event_dict(event: JobEventModel) -> dict[str, object]:
        return {
            "sequence": event.sequence,
            "job_id": event.job_id,
            "kind": event.kind,
            "level": event.level,
            "message": event.message,
            "progress": event.progress,
            "payload": _loads(event.payload_json),
            "created_at": event.created_at,
        }

    def _append_event(
        self,
        session,
        job: JobModel,
        *,
        kind: str,
        message: str,
        progress: int | None = None,
        level: str = "info",
        payload: dict[str, object] | None = None,
    ) -> JobEventModel:
        next_sequence = session.execute(
            update(JobModel)
            .where(JobModel.id == job.id)
            .values(event_sequence=JobModel.event_sequence + 1)
            .returning(JobModel.event_sequence)
            .execution_options(synchronize_session=False)
        ).scalar_one()
        set_committed_value(job, "event_sequence", next_sequence)
        event = JobEventModel(
            job_id=job.id,
            sequence=next_sequence,
            kind=kind,
            level=level,
            message=message,
            progress=progress,
            payload_json=json.dumps(payload or {}, ensure_ascii=False, sort_keys=True),
            created_at=_now(),
        )
        session.add(event)
        self.logs.append(
            job.id,
            {
                "sequence": event.sequence,
                "kind": kind,
                "level": level,
                "message": message,
                "progress": progress,
                "payload": payload or {},
            },
        )
        return event

    def create_job(
        self,
        *,
        kind: str,
        title: str,
        resource_keys: tuple[str, ...],
        parameters: dict[str, object],
    ) -> dict[str, object]:
        job_id = str(uuid.uuid4())
        now = _now()
        with self.database.sessions.begin() as session:
            for resource_key in resource_keys:
                current = session.get(ResourceLockModel, resource_key)
                if current is not None:
                    raise ResourceBusyError(resource_key, current.job_id)
            job = JobModel(
                id=job_id,
                kind=kind,
                title=title,
                state="queued",
                progress=0,
                message="任务已进入队列",
                resource_keys_json=json.dumps(resource_keys, ensure_ascii=False),
                parameters_json=json.dumps(parameters, ensure_ascii=False, sort_keys=True),
                log_path=str(self.logs.path_for(job_id)),
                event_sequence=0,
                cancel_requested=False,
                created_at=now,
                updated_at=now,
            )
            session.add(job)
            session.flush()
            for resource_key in resource_keys:
                session.add(ResourceLockModel(resource_key=resource_key, job_id=job_id, acquired_at=now))
            self._append_event(
                session,
                job,
                kind="state",
                message="任务已创建，正在等待执行",
                progress=0,
                payload={"state": "queued"},
            )
            try:
                session.flush()
            except IntegrityError as exc:
                raise ResourceBusyError(resource_keys[0], "unknown") from exc
            return self._job_dict(job)

    def get_job(self, job_id: str) -> dict[str, object]:
        with self.database.sessions() as session:
            job = session.get(JobModel, job_id)
            if job is None:
                raise JobNotFoundError(job_id)
            return self._job_dict(job)

    def list_jobs(self, *, limit: int = 50) -> list[dict[str, object]]:
        with self.database.sessions() as session:
            jobs = session.scalars(
                select(JobModel).order_by(desc(JobModel.created_at)).limit(max(1, min(limit, 200)))
            ).all()
            return [self._job_dict(job) for job in jobs]

    def list_events(self, job_id: str, *, after: int = 0, limit: int = 500) -> list[dict[str, object]]:
        with self.database.sessions() as session:
            if session.get(JobModel, job_id) is None:
                raise JobNotFoundError(job_id)
            events = session.scalars(
                select(JobEventModel)
                .where(JobEventModel.job_id == job_id, JobEventModel.sequence > max(after, 0))
                .order_by(JobEventModel.sequence)
                .limit(max(1, min(limit, 1000)))
            ).all()
            return [self._event_dict(event) for event in events]

    def transition(
        self,
        job_id: str,
        state: JobState,
        *,
        message: str,
        progress: int | None = None,
        event_kind: str = "state",
        payload: dict[str, object] | None = None,
        level: str = "info",
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> dict[str, object]:
        with self.database.sessions.begin() as session:
            job = session.get(JobModel, job_id)
            if job is None:
                raise JobNotFoundError(job_id)
            current = job.state
            if state != current and state not in ALLOWED_TRANSITIONS[current]:
                raise InvalidJobTransitionError(f"任务不能从 {current} 进入 {state}")
            now = _now()
            job.state = state
            job.message = message
            job.updated_at = now
            if progress is not None:
                job.progress = min(max(progress, 0), 100)
            if job.started_at is None and state in {"preparing", "running"}:
                job.started_at = now
            if state in TERMINAL_JOB_STATES:
                job.finished_at = now
            job.error_code = error_code
            job.error_message = error_message
            event_payload = {"state": state, **(payload or {})}
            self._append_event(
                session,
                job,
                kind=event_kind,
                message=message,
                progress=job.progress,
                level=level,
                payload=event_payload,
            )
            session.flush()
            return self._job_dict(job)

    def request_cancel(self, job_id: str) -> dict[str, object]:
        with self.database.sessions.begin() as session:
            job = session.get(JobModel, job_id)
            if job is None:
                raise JobNotFoundError(job_id)
            if job.state in TERMINAL_JOB_STATES:
                return self._job_dict(job)
            if not job.cancel_requested:
                job.cancel_requested = True
                job.updated_at = _now()
                self._append_event(
                    session,
                    job,
                    kind="cancel_requested",
                    message="已收到停止请求，正在安全结束任务",
                    progress=job.progress,
                    level="warning",
                )
            return self._job_dict(job)

    def release_resources(self, job_id: str) -> None:
        with self.database.sessions.begin() as session:
            session.execute(delete(ResourceLockModel).where(ResourceLockModel.job_id == job_id))

    def interrupt_active_jobs(self) -> int:
        with self.database.sessions.begin() as session:
            jobs = session.scalars(select(JobModel).where(JobModel.state.in_(ACTIVE_JOB_STATES))).all()
            for job in jobs:
                job.state = "interrupted"
                job.message = "后端重启时任务仍未结束，已标记为中断"
                job.updated_at = _now()
                job.finished_at = job.updated_at
                self._append_event(
                    session,
                    job,
                    kind="state",
                    message=job.message,
                    progress=job.progress,
                    level="warning",
                    payload={"state": "interrupted", "reason": "backend_restart"},
                )
            session.execute(delete(ResourceLockModel))
            return len(jobs)

    def state_counts(self) -> dict[str, int]:
        with self.database.sessions() as session:
            rows = session.execute(
                select(JobModel.state, func.count(JobModel.id)).group_by(JobModel.state)
            ).all()
            return {str(state): int(count) for state, count in rows}
