from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from armcanvas.api.schemas import ErrorResponse
from armcanvas.domain.hardware import HardwareProfileNotFoundError, UnsafeHardwareProfileError
from armcanvas.domain.jobs import JobNotFoundError, ResourceBusyError


@dataclass(slots=True)
class ApiProblem(Exception):
    status_code: int
    code: str
    message: str
    details: dict[str, Any] = field(default_factory=dict)
    suggested_actions: tuple[str, ...] = ()


def _trace_id(request: Request) -> str:
    return getattr(request.state, "trace_id", str(uuid.uuid4()))


def _response(request: Request, problem: ApiProblem) -> JSONResponse:
    body = ErrorResponse(
        code=problem.code,
        message=problem.message,
        details=problem.details,
        suggested_actions=list(problem.suggested_actions),
        trace_id=_trace_id(request),
    )
    return JSONResponse(status_code=problem.status_code, content=body.model_dump(mode="json"))


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiProblem)
    async def api_problem_handler(request: Request, exc: ApiProblem) -> JSONResponse:
        return _response(request, exc)

    @app.exception_handler(JobNotFoundError)
    async def job_not_found_handler(request: Request, exc: JobNotFoundError) -> JSONResponse:
        return _response(
            request,
            ApiProblem(404, "job_not_found", "没有找到这个任务", {"job_id": str(exc)}),
        )

    @app.exception_handler(ResourceBusyError)
    async def resource_busy_handler(request: Request, exc: ResourceBusyError) -> JSONResponse:
        return _response(
            request,
            ApiProblem(
                409,
                "resource_busy",
                "Mock Robot 正在被另一个任务使用",
                {"resource_key": exc.resource_key, "holder_job_id": exc.holder_job_id},
                ("打开任务中心查看正在运行的任务", "等待任务结束，或先安全停止它"),
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        return _response(
            request,
            ApiProblem(
                422,
                "request_validation_failed",
                "提交的信息不完整或格式不正确",
                {"errors": exc.errors()},
                ("检查标红字段后重新提交",),
            ),
        )

    @app.exception_handler(HardwareProfileNotFoundError)
    async def hardware_profile_not_found_handler(
        request: Request, exc: HardwareProfileNotFoundError
    ) -> JSONResponse:
        return _response(
            request,
            ApiProblem(
                404,
                "hardware_profile_not_found",
                "没有找到这个硬件 Profile",
                {"profile_id": str(exc)},
            ),
        )

    @app.exception_handler(UnsafeHardwareProfileError)
    async def unsafe_hardware_profile_handler(
        request: Request, exc: UnsafeHardwareProfileError
    ) -> JSONResponse:
        return _response(
            request,
            ApiProblem(
                409,
                "unsafe_hardware_profile",
                str(exc),
                suggested_actions=("按页面向导重新检查供电、端口和安全项",),
            ),
        )
