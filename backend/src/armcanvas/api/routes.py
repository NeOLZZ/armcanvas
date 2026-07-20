from __future__ import annotations

import asyncio
import grp
import os
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from armcanvas import __version__
from armcanvas.api.dependencies import (
    get_coordinator,
    get_hardware_repository,
    get_repository,
    get_settings,
)
from armcanvas.api.schemas import (
    CompatibilityResponse,
    DashboardResponse,
    ErrorResponse,
    HardwarePreflightResponse,
    HardwareProfileCreate,
    HardwareProfileListResponse,
    HardwareProfileRead,
    HealthResponse,
    JobEventListResponse,
    JobListResponse,
    JobRead,
    MockJobCreate,
    SerialDiscoveryResponse,
    SystemInfoResponse,
    SystemReportResponse,
)
from armcanvas.compat.probe import LeRobotCapabilityProbe
from armcanvas.devices.probe import DeviceProbe
from armcanvas.jobs.runner import JobCoordinator
from armcanvas.paths import AppPaths
from armcanvas.persistence.hardware_repository import HardwareProfileRepository
from armcanvas.persistence.repository import JobRepository
from armcanvas.settings import Settings
from armcanvas.system.probe import build_doctor_report

router = APIRouter(
    prefix="/api/v1",
    responses={
        404: {"model": ErrorResponse, "description": "资源不存在"},
        409: {"model": ErrorResponse, "description": "资源正忙"},
        422: {"model": ErrorResponse, "description": "请求校验失败"},
    },
)

RepositoryDependency = Annotated[JobRepository, Depends(get_repository)]
CoordinatorDependency = Annotated[JobCoordinator, Depends(get_coordinator)]
SettingsDependency = Annotated[Settings, Depends(get_settings)]
HardwareRepositoryDependency = Annotated[HardwareProfileRepository, Depends(get_hardware_repository)]


@router.get("/health", response_model=HealthResponse, tags=["系统"])
def health() -> HealthResponse:
    return HealthResponse(status="ok", service="armcanvas-api", version=__version__)


@router.get("/system/info", response_model=SystemInfoResponse, tags=["系统"])
def system_info(settings: SettingsDependency) -> dict[str, object]:
    paths = AppPaths.from_environment()
    return {
        "app_name": "ArmCanvas",
        "app_version": __version__,
        "api_version": "v1",
        "mode": "hardware" if settings.hardware_writes_enabled else "mock",
        "hardware_writes_enabled": settings.hardware_writes_enabled,
        "paths": {
            "data": str(paths.data),
            "cache": str(paths.cache),
            "config": str(paths.config),
            "database": settings.resolved_database_url(),
        },
    }


@router.post("/system/checks", response_model=SystemReportResponse, tags=["系统"])
async def run_system_checks() -> dict[str, object]:
    return await asyncio.to_thread(build_doctor_report)


@router.get("/compatibility", response_model=CompatibilityResponse, tags=["系统"])
async def compatibility() -> dict[str, object]:
    report = await asyncio.to_thread(LeRobotCapabilityProbe().run)
    return {
        "supported_lerobot": ">=0.6.0,<0.7.0",
        "phase": "phase_1",
        "capabilities": report.to_dict(),
    }


@router.get("/dashboard", response_model=DashboardResponse, tags=["总览"])
async def dashboard(repository: RepositoryDependency) -> dict[str, object]:
    jobs, counts = await asyncio.gather(
        asyncio.to_thread(repository.list_jobs, limit=5),
        asyncio.to_thread(repository.state_counts),
    )
    return {
        "phase": "phase_1",
        "phase_title": "工程骨架与 Mock 体验",
        "safe_mode": True,
        "stages": [
            {
                "key": "environment",
                "title": "环境体检",
                "description": "确认 Python、GPU、LeRobot、串口与相机",
                "status": "current",
            },
            {
                "key": "hardware",
                "title": "硬件设置",
                "description": "确认机械臂版本、电压与端口角色",
                "status": "locked",
            },
            {
                "key": "calibration",
                "title": "校准与遥操作",
                "description": "分步校准 Leader/Follower 并验证跟随",
                "status": "locked",
            },
            {
                "key": "capture",
                "title": "数据采集",
                "description": "录制、检查并管理 episode",
                "status": "locked",
            },
            {
                "key": "training",
                "title": "训练与评估",
                "description": "训练 ACT 并进行安全评估",
                "status": "locked",
            },
        ],
        "job_counts": counts,
        "recent_jobs": jobs,
    }


@router.post("/jobs/mock", response_model=JobRead, status_code=201, tags=["任务"])
async def create_mock_job(
    payload: MockJobCreate,
    coordinator: CoordinatorDependency,
) -> dict[str, object]:
    return await asyncio.to_thread(
        coordinator.create_mock_job,
        title=payload.title,
        step_delay_ms=payload.step_delay_ms,
    )


@router.get("/jobs", response_model=JobListResponse, tags=["任务"])
async def list_jobs(
    repository: RepositoryDependency,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, object]:
    jobs = await asyncio.to_thread(repository.list_jobs, limit=limit)
    return {"items": jobs, "total": len(jobs)}


@router.get("/jobs/{job_id}", response_model=JobRead, tags=["任务"])
async def get_job(job_id: str, repository: RepositoryDependency) -> dict[str, object]:
    return await asyncio.to_thread(repository.get_job, job_id)


@router.get("/jobs/{job_id}/events", response_model=JobEventListResponse, tags=["任务"])
async def list_job_events(
    job_id: str,
    repository: RepositoryDependency,
    after: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, object]:
    events = await asyncio.to_thread(repository.list_events, job_id, after=after)
    next_after = int(events[-1]["sequence"]) if events else after
    return {"items": events, "next_after": next_after}


@router.post("/jobs/{job_id}/cancel", response_model=JobRead, tags=["任务"])
async def cancel_job(job_id: str, coordinator: CoordinatorDependency) -> dict[str, object]:
    return await asyncio.to_thread(coordinator.request_cancel, job_id)


def _has_dialout_permission() -> bool:
    try:
        dialout_gid = grp.getgrnam("dialout").gr_gid
    except KeyError:
        return False
    return dialout_gid in os.getgroups()


@router.get("/hardware/serial", response_model=SerialDiscoveryResponse, tags=["硬件设置"])
async def discover_serial_devices() -> dict[str, object]:
    devices = await asyncio.to_thread(DeviceProbe().serial_ports)
    return {
        "items": [device.to_dict() for device in devices],
        "permission_group": "dialout",
        "current_user_has_permission": _has_dialout_permission(),
    }


@router.get(
    "/hardware/profiles",
    response_model=HardwareProfileListResponse,
    tags=["硬件设置"],
)
async def list_hardware_profiles(repository: HardwareRepositoryDependency) -> dict[str, object]:
    profiles = await asyncio.to_thread(repository.list)
    return {"items": profiles}


@router.post(
    "/hardware/profiles",
    response_model=HardwareProfileRead,
    status_code=201,
    tags=["硬件设置"],
)
async def create_hardware_profile(
    payload: HardwareProfileCreate,
    repository: HardwareRepositoryDependency,
) -> dict[str, object]:
    return await asyncio.to_thread(repository.create, **payload.model_dump())


@router.get(
    "/hardware/profiles/{profile_id}/preflight",
    response_model=HardwarePreflightResponse,
    tags=["硬件设置"],
)
async def hardware_preflight(
    profile_id: str,
    repository: HardwareRepositoryDependency,
    settings: SettingsDependency,
) -> dict[str, object]:
    profile = await asyncio.to_thread(repository.get, profile_id)
    devices = await asyncio.to_thread(DeviceProbe().serial_ports)
    by_path = {device.path: device for device in devices}
    blockers: list[str] = []
    warnings: list[str] = []
    for role, path in (("Leader", str(profile["leader_port"])), ("Follower", str(profile["follower_port"]))):
        device = by_path.get(path)
        if device is None:
            blockers.append(f"{role} 端口 {path} 当前不存在")
        elif not device.accessible:
            blockers.append(f"{role} 端口 {path} 缺少读写权限")
    if not _has_dialout_permission():
        blockers.append("当前用户尚未加入 dialout 组")
    if not settings.hardware_writes_enabled:
        warnings.append("后端仍在只读模式；真实动作需要显式启用硬件写入")
    return {
        "profile": profile,
        "ready": not blockers,
        "hardware_writes_enabled": settings.hardware_writes_enabled,
        "blockers": blockers,
        "warnings": warnings,
    }
