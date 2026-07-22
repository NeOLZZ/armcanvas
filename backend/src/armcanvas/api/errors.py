from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from armcanvas.adapters.so101 import HardwarePreflightError, HardwareWriteDisabledError
from armcanvas.api.schemas import ErrorResponse
from armcanvas.cameras.preview import CameraUnavailableError
from armcanvas.compat.guard import UnsafeLeRobotInstallationError
from armcanvas.domain.capture import (
    CaptureRecipeNotFoundError,
    DatasetInspectionError,
    DatasetNotFoundError,
    UnsafeCaptureConfigurationError,
)
from armcanvas.domain.hardware import HardwareProfileNotFoundError, UnsafeHardwareProfileError
from armcanvas.domain.jobs import JobNotFoundError, ResourceBusyError
from armcanvas.domain.training import (
    EvaluationNotFoundError,
    ModelNotFoundError,
    TrainingRecipeNotFoundError,
    UnsafeTrainingConfigurationError,
)
from armcanvas.persistence.camera_repository import CameraConfigNotFoundError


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
                "任务需要的设备或资源正在被占用",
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
                "没有找到这个硬件配置",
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

    @app.exception_handler(HardwareWriteDisabledError)
    async def hardware_write_disabled_handler(
        request: Request, exc: HardwareWriteDisabledError
    ) -> JSONResponse:
        return _response(
            request,
            ApiProblem(
                409,
                "hardware_writes_disabled",
                str(exc),
                suggested_actions=(
                    "确认已理解真实硬件风险后，使用 ARMCANVAS_HARDWARE_WRITES_ENABLED=true 启动后端",
                ),
            ),
        )

    @app.exception_handler(HardwarePreflightError)
    async def hardware_preflight_error_handler(request: Request, exc: HardwarePreflightError) -> JSONResponse:
        return _response(
            request,
            ApiProblem(
                409,
                "hardware_preflight_failed",
                str(exc),
                suggested_actions=("查看页面阻塞项和任务最新提示后重试",),
            ),
        )

    @app.exception_handler(UnsafeLeRobotInstallationError)
    async def unsafe_lerobot_installation_handler(
        request: Request, exc: UnsafeLeRobotInstallationError
    ) -> JSONResponse:
        return _response(
            request,
            ApiProblem(
                409,
                "unsafe_lerobot_installation",
                str(exc),
                suggested_actions=("激活 ArmCanvas 专属环境后重新启动后端",),
            ),
        )

    @app.exception_handler(CameraUnavailableError)
    async def camera_unavailable_handler(request: Request, exc: CameraUnavailableError) -> JSONResponse:
        return _response(
            request,
            ApiProblem(
                409,
                "camera_unavailable",
                str(exc),
                suggested_actions=(
                    "关闭其他摄像头程序后重试",
                    "确认选择了正确的 /dev/video* 节点",
                ),
            ),
        )

    @app.exception_handler(CameraConfigNotFoundError)
    async def camera_config_not_found_handler(
        request: Request, exc: CameraConfigNotFoundError
    ) -> JSONResponse:
        return _response(
            request,
            ApiProblem(
                404,
                "camera_config_not_found",
                "没有找到这个相机配置",
                {"camera_id": str(exc)},
            ),
        )

    @app.exception_handler(CaptureRecipeNotFoundError)
    async def capture_recipe_not_found_handler(
        request: Request, exc: CaptureRecipeNotFoundError
    ) -> JSONResponse:
        return _response(
            request,
            ApiProblem(
                404,
                "capture_recipe_not_found",
                "没有找到这个采集配方",
                {"recipe_id": str(exc)},
            ),
        )

    @app.exception_handler(DatasetNotFoundError)
    async def dataset_not_found_handler(request: Request, exc: DatasetNotFoundError) -> JSONResponse:
        return _response(
            request,
            ApiProblem(
                404,
                "dataset_not_found",
                "没有找到这个本地数据集",
                {"dataset_id": str(exc)},
            ),
        )

    @app.exception_handler(UnsafeCaptureConfigurationError)
    async def unsafe_capture_configuration_handler(
        request: Request, exc: UnsafeCaptureConfigurationError
    ) -> JSONResponse:
        return _response(
            request,
            ApiProblem(
                409,
                "unsafe_capture_configuration",
                str(exc),
                suggested_actions=("检查采集配方、相机和恢复目标后重试",),
            ),
        )

    @app.exception_handler(DatasetInspectionError)
    async def dataset_inspection_error_handler(request: Request, exc: DatasetInspectionError) -> JSONResponse:
        return _response(
            request,
            ApiProblem(
                409,
                "dataset_inspection_failed",
                str(exc),
                suggested_actions=("确认数据集已经 finalize，且本地文件没有被移动或修改",),
            ),
        )

    @app.exception_handler(TrainingRecipeNotFoundError)
    async def training_recipe_not_found_handler(
        request: Request, exc: TrainingRecipeNotFoundError
    ) -> JSONResponse:
        return _response(
            request,
            ApiProblem(404, "training_recipe_not_found", "没有找到这个训练配方", {"id": str(exc)}),
        )

    @app.exception_handler(ModelNotFoundError)
    async def model_not_found_handler(request: Request, exc: ModelNotFoundError) -> JSONResponse:
        return _response(
            request,
            ApiProblem(404, "model_not_found", "没有找到这个本地模型", {"id": str(exc)}),
        )

    @app.exception_handler(EvaluationNotFoundError)
    async def evaluation_not_found_handler(request: Request, exc: EvaluationNotFoundError) -> JSONResponse:
        return _response(
            request,
            ApiProblem(404, "evaluation_not_found", "没有找到这个评估记录", {"id": str(exc)}),
        )

    @app.exception_handler(UnsafeTrainingConfigurationError)
    async def unsafe_training_configuration_handler(
        request: Request, exc: UnsafeTrainingConfigurationError
    ) -> JSONResponse:
        return _response(
            request,
            ApiProblem(
                409,
                "unsafe_training_configuration",
                str(exc),
                suggested_actions=("检查数据质检、策略依赖、GPU 资源和模型 schema 后重试",),
            ),
        )
