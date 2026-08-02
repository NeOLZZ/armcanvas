from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware

from armcanvas import __version__
from armcanvas.api.errors import install_error_handlers
from armcanvas.api.routes import router
from armcanvas.cameras.preview import CameraPreviewService
from armcanvas.datasets.index import DatasetIndex
from armcanvas.datasets.inspection import DatasetInspectionService
from armcanvas.domain.jobs import TERMINAL_JOB_STATES, JobNotFoundError
from armcanvas.hardware.calibration_store import CalibrationStore
from armcanvas.inference.index import InferenceIndex
from armcanvas.jobs.runner import JobCoordinator
from armcanvas.paths import AppPaths
from armcanvas.persistence import (
    CameraConfigRepository,
    CaptureRecipeRepository,
    Database,
    HardwareProfileRepository,
    JobRepository,
    TrainingRecipeRepository,
)
from armcanvas.persistence.log_store import JobLogStore
from armcanvas.settings import Settings
from armcanvas.training.model_index import ModelIndex


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or Settings.from_environment()
    database = Database(resolved_settings)
    paths = AppPaths.from_environment()
    paths.ensure()
    repository = JobRepository(database, JobLogStore(paths.logs / "jobs"))
    hardware_repository = HardwareProfileRepository(database)
    calibration_store = CalibrationStore(paths)
    camera_repository = CameraConfigRepository(database)
    capture_repository = CaptureRecipeRepository(database)
    training_repository = TrainingRecipeRepository(database)
    dataset_index = DatasetIndex(paths)
    dataset_inspection = DatasetInspectionService(dataset_index)
    model_index = ModelIndex(paths)
    inference_index = InferenceIndex(paths)
    camera_preview = CameraPreviewService()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        await asyncio.to_thread(database.initialize)
        profiles = await asyncio.to_thread(hardware_repository.list)
        await asyncio.to_thread(
            calibration_store.reconcile_profiles,
            profiles,
            hardware_repository.equivalent_profiles,
        )
        active_jobs = await asyncio.to_thread(repository.list_jobs, limit=200)
        active_jobs = [
            job
            for job in active_jobs
            if job["state"] in {"queued", "preparing", "waiting_for_user", "running", "finalizing"}
        ]
        await asyncio.to_thread(repository.interrupt_active_jobs)
        for job in active_jobs:
            parameters = job["parameters"]
            dataset_id = parameters.get("dataset_id")
            if dataset_id and job["kind"] in {
                "so101_capture",
                "dataset_derive",
                "policy_inference",
            }:
                try:
                    await asyncio.to_thread(
                        dataset_index.update,
                        str(dataset_id),
                        status="interrupted",
                        last_error="后端重启时写入任务仍在运行",
                    )
                except Exception:  # noqa: BLE001 - 启动恢复不能阻止 API 启动
                    pass
            model_id = parameters.get("model_id")
            if model_id and job["kind"] == "policy_training":
                try:
                    await asyncio.to_thread(
                        model_index.update,
                        str(model_id),
                        status="interrupted",
                        last_error="后端重启时训练任务仍在运行",
                    )
                except Exception:  # noqa: BLE001 - 可能尚未写出模型清单
                    pass
            inference_id = parameters.get("inference_id")
            if inference_id and job["kind"] == "policy_inference":
                try:
                    await asyncio.to_thread(
                        inference_index.update,
                        str(inference_id),
                        status="interrupted",
                        last_error="后端重启时推理任务仍在运行",
                    )
                except Exception:  # noqa: BLE001 - 可能尚未写出推理记录
                    pass
        coordinator = JobCoordinator(
            repository,
            dataset_index=dataset_index,
            camera_preview=camera_preview,
            model_index=model_index,
            inference_index=inference_index,
        )
        app.state.coordinator = coordinator
        try:
            yield
        finally:
            await asyncio.to_thread(coordinator.shutdown)
            await asyncio.to_thread(database.dispose)

    app = FastAPI(
        title="ArmCanvas API",
        summary="面向 LeRobot 新手的中文机械臂工作台 API",
        description=(
            "提供受网页安全门保护的 SO-101 初始化、校准、数据、训练、推理、深度相机与诊断闭环。"
        ),
        version=__version__,
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )
    app.state.settings = resolved_settings
    app.state.database = database
    app.state.repository = repository
    app.state.hardware_repository = hardware_repository
    app.state.calibration_store = calibration_store
    app.state.camera_repository = camera_repository
    app.state.capture_repository = capture_repository
    app.state.training_repository = training_repository
    app.state.dataset_index = dataset_index
    app.state.dataset_inspection = dataset_inspection
    app.state.model_index = model_index
    app.state.inference_index = inference_index
    app.state.camera_preview = camera_preview
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved_settings.allowed_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Request-ID"],
    )

    @app.middleware("http")
    async def attach_trace_id(request, call_next):
        request.state.trace_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        response = await call_next(request)
        response.headers["X-Trace-ID"] = request.state.trace_id
        return response

    install_error_handlers(app)
    app.include_router(router)

    @app.websocket("/api/v1/jobs/{job_id}/stream")
    async def stream_job(websocket: WebSocket, job_id: str) -> None:
        await websocket.accept()
        try:
            after = max(int(websocket.query_params.get("after", "0")), 0)
        except ValueError:
            after = 0
        try:
            while True:
                job = await asyncio.to_thread(repository.get_job, job_id)
                events = await asyncio.to_thread(repository.list_events, job_id, after=after)
                if events:
                    after = int(events[-1]["sequence"])
                    await websocket.send_json(
                        jsonable_encoder({"type": "events", "events": events, "next_after": after})
                    )
                await websocket.send_json(jsonable_encoder({"type": "snapshot", "job": job}))
                if job["state"] in TERMINAL_JOB_STATES:
                    await websocket.close(code=1000)
                    return
                await asyncio.sleep(0.25)
        except JobNotFoundError:
            await websocket.send_json(
                {"type": "error", "code": "job_not_found", "message": "没有找到这个任务"}
            )
            await websocket.close(code=4404)
        except WebSocketDisconnect:
            return

    return app


app = create_app()


def run() -> None:
    settings = Settings.from_environment()
    uvicorn.run(
        "armcanvas.api.main:app",
        host=settings.host,
        port=settings.port,
        reload=False,
        access_log=True,
    )
