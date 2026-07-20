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
from armcanvas.domain.jobs import TERMINAL_JOB_STATES, JobNotFoundError
from armcanvas.jobs.runner import JobCoordinator
from armcanvas.paths import AppPaths
from armcanvas.persistence import Database, HardwareProfileRepository, JobRepository
from armcanvas.persistence.log_store import JobLogStore
from armcanvas.settings import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or Settings.from_environment()
    database = Database(resolved_settings)
    paths = AppPaths.from_environment()
    paths.ensure()
    repository = JobRepository(database, JobLogStore(paths.logs / "jobs"))
    hardware_repository = HardwareProfileRepository(database)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        await asyncio.to_thread(database.initialize)
        await asyncio.to_thread(repository.interrupt_active_jobs)
        coordinator = JobCoordinator(repository)
        app.state.coordinator = coordinator
        try:
            yield
        finally:
            await asyncio.to_thread(coordinator.shutdown)
            await asyncio.to_thread(database.dispose)

    app = FastAPI(
        title="ArmCanvas API",
        summary="面向 LeRobot 新手的中文机械臂工作台 API",
        description="Phase 1 仅开放只读诊断和 Mock Robot，不执行真实硬件动作。",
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
