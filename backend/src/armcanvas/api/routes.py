from __future__ import annotations

import asyncio
import grp
import importlib.util
import os
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse, StreamingResponse

from armcanvas import __version__
from armcanvas.adapters.so101 import (
    HardwarePreflightError,
    HardwareWriteDisabledError,
    resolve_profile_ports,
)
from armcanvas.api.dependencies import (
    get_calibration_store,
    get_camera_preview,
    get_camera_repository,
    get_capture_repository,
    get_coordinator,
    get_dataset_index,
    get_dataset_inspection,
    get_hardware_repository,
    get_inference_index,
    get_model_index,
    get_repository,
    get_settings,
    get_training_repository,
)
from armcanvas.api.errors import ApiProblem
from armcanvas.api.schemas import (
    CameraConfigCreate,
    CameraConfigListResponse,
    CameraConfigRead,
    CameraDiscoveryResponse,
    CameraProbeRequest,
    CameraProbeResponse,
    CaptureEstimateResponse,
    CaptureRecipeCreate,
    CaptureRecipeListResponse,
    CaptureRecipeRead,
    CaptureStart,
    CompatibilityResponse,
    DashboardResponse,
    DatasetListResponse,
    DatasetRead,
    DatasetSchemaResponse,
    DerivedDatasetCreate,
    DiagnosticBundleRead,
    EpisodeListResponse,
    EpisodeRead,
    EpisodeReviewCreate,
    EpisodeTimelineResponse,
    ErrorResponse,
    HardwareJobInput,
    HardwareJobStart,
    HardwarePreflightResponse,
    HardwareProfileCreate,
    HardwareProfileListResponse,
    HardwareProfileRead,
    HardwareProfileRename,
    HardwareProgressResponse,
    HealthResponse,
    HuggingFaceStatusResponse,
    InferenceListResponse,
    InferenceRead,
    InferenceResultCreate,
    InferenceStart,
    IntegrationStatusResponse,
    JobEventListResponse,
    JobListResponse,
    JobRead,
    ModelListResponse,
    ModelRead,
    ModelResume,
    NumericCalibrationCommand,
    NumericCalibrationLiveRead,
    PlatformReportResponse,
    PolicyListResponse,
    ReplayStart,
    SerialDiscoveryResponse,
    SystemInfoResponse,
    SystemReportResponse,
    TrainingRecipeCreate,
    TrainingRecipeListResponse,
    TrainingRecipeRead,
    TrainingResourceResponse,
    TrainingStart,
    UsbReportResponse,
)
from armcanvas.cameras.discovery import camera_backend_report
from armcanvas.cameras.preview import CameraPreviewService
from armcanvas.compat.probe import LeRobotCapabilityProbe
from armcanvas.datasets.index import DatasetIndex
from armcanvas.datasets.inspection import DatasetInspectionService
from armcanvas.devices.probe import DeviceProbe
from armcanvas.domain.capture import (
    UnsafeCaptureConfigurationError,
    estimate_capture_bytes,
    validate_capture_recipe,
)
from armcanvas.domain.training import UnsafeTrainingConfigurationError, policy_catalog
from armcanvas.hardware.calibration_store import ArmRole, CalibrationFile, CalibrationStore
from armcanvas.inference.index import InferenceIndex
from armcanvas.jobs.runner import JobCoordinator
from armcanvas.paths import AppPaths
from armcanvas.persistence.camera_repository import CameraConfigRepository
from armcanvas.persistence.capture_repository import CaptureRecipeRepository
from armcanvas.persistence.hardware_repository import HardwareProfileRepository
from armcanvas.persistence.repository import JobRepository
from armcanvas.persistence.training_repository import TrainingRecipeRepository
from armcanvas.settings import Settings
from armcanvas.system.diagnostic_bundle import DiagnosticBundleService
from armcanvas.system.platform import platform_report, usb_report
from armcanvas.system.probe import build_doctor_report
from armcanvas.training.model_index import ModelIndex
from armcanvas.training.resources import training_resource_report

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
CalibrationStoreDependency = Annotated[CalibrationStore, Depends(get_calibration_store)]
CameraRepositoryDependency = Annotated[CameraConfigRepository, Depends(get_camera_repository)]
CameraPreviewDependency = Annotated[CameraPreviewService, Depends(get_camera_preview)]
CaptureRepositoryDependency = Annotated[CaptureRecipeRepository, Depends(get_capture_repository)]
DatasetIndexDependency = Annotated[DatasetIndex, Depends(get_dataset_index)]
DatasetInspectionDependency = Annotated[
    DatasetInspectionService,
    Depends(get_dataset_inspection),
]
TrainingRepositoryDependency = Annotated[
    TrainingRecipeRepository,
    Depends(get_training_repository),
]
ModelIndexDependency = Annotated[ModelIndex, Depends(get_model_index)]
InferenceIndexDependency = Annotated[InferenceIndex, Depends(get_inference_index)]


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
        "mode": "hardware",
        "hardware_writes_enabled": settings.hardware_writes_enabled,
        "paths": {
            "data": str(paths.data),
            "cache": str(paths.cache),
            "config": str(paths.config),
            "database": settings.resolved_database_url(),
        },
        "network": {
            "bind_host": settings.host,
            "local_only": settings.host in {"127.0.0.1", "localhost", "::1"},
            "allowed_origins": list(settings.allowed_origins),
            "authentication_enabled": False,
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
        "phase": "phase_6",
        "capabilities": report.to_dict(),
    }


@router.get("/diagnostics/platform", response_model=PlatformReportResponse, tags=["诊断"])
async def diagnose_platform() -> dict[str, object]:
    return await asyncio.to_thread(platform_report)


@router.get("/diagnostics/usb", response_model=UsbReportResponse, tags=["诊断"])
async def diagnose_usb(cameras: CameraRepositoryDependency) -> dict[str, object]:
    configs = await asyncio.to_thread(cameras.list)
    return await asyncio.to_thread(usb_report, configs)


@router.post(
    "/diagnostics/bundles",
    response_model=DiagnosticBundleRead,
    status_code=201,
    tags=["诊断"],
)
async def create_diagnostic_bundle(
    jobs: RepositoryDependency,
    cameras: CameraRepositoryDependency,
    datasets: DatasetIndexDependency,
    models: ModelIndexDependency,
    inferences: InferenceIndexDependency,
) -> dict[str, object]:
    camera_configs = await asyncio.to_thread(cameras.list)
    job_items = await asyncio.to_thread(jobs.list_jobs, limit=50)
    reports = {
        "doctor": await asyncio.to_thread(build_doctor_report),
        "platform": await asyncio.to_thread(platform_report),
        "usb": await asyncio.to_thread(usb_report, camera_configs),
        "camera-backends": await asyncio.to_thread(camera_backend_report),
        "datasets": await asyncio.to_thread(datasets.list),
        "models": await asyncio.to_thread(models.list),
        "inferences": await asyncio.to_thread(inferences.list),
    }
    bundle = await asyncio.to_thread(
        DiagnosticBundleService(AppPaths.from_environment()).create,
        reports=reports,
        jobs=job_items,
    )
    bundle["download_url"] = f"/api/v1/diagnostics/bundles/{bundle['id']}"
    return bundle


@router.get("/diagnostics/bundles/{bundle_id}", tags=["诊断"])
async def download_diagnostic_bundle(bundle_id: str) -> FileResponse:
    try:
        path = await asyncio.to_thread(
            DiagnosticBundleService(AppPaths.from_environment()).resolve,
            bundle_id,
        )
    except (FileNotFoundError, OSError) as exc:
        raise ApiProblem(404, "diagnostic_bundle_not_found", "诊断包不存在或已被清理") from exc
    return FileResponse(
        path,
        media_type="application/zip",
        filename=path.name,
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/dashboard", response_model=DashboardResponse, tags=["总览"])
async def dashboard(
    repository: RepositoryDependency,
    hardware_repository: HardwareRepositoryDependency,
) -> dict[str, object]:
    jobs, counts, profiles = await asyncio.gather(
        asyncio.to_thread(repository.list_jobs, limit=5),
        asyncio.to_thread(repository.state_counts),
        asyncio.to_thread(hardware_repository.list),
    )
    has_profile = bool(profiles)
    return {
        "phase": "phase_6",
        "phase_title": "相机、平台诊断与发布加固",
        "stages": [
            {
                "key": "environment",
                "title": "环境体检",
                "description": "确认 Python、GPU、LeRobot、串口与相机",
                "status": "available",
            },
            {
                "key": "hardware",
                "title": "硬件设置",
                "description": "确认机械臂版本、电压与端口角色",
                "status": "available" if has_profile else "current",
            },
            {
                "key": "calibration",
                "title": "校准与遥操作",
                "description": "分步校准 Leader/Follower 并验证跟随",
                "status": "current" if has_profile else "locked",
            },
            {
                "key": "capture",
                "title": "数据采集",
                "description": "录制并管理可恢复的 episode",
                "status": "available" if has_profile else "locked",
            },
            {
                "key": "review",
                "title": "数据质检",
                "description": "同步查看视频与关节曲线，筛选并安全回放",
                "status": "available",
            },
            {
                "key": "training",
                "title": "训练与推理",
                "description": "训练 ACT 或兼容策略，再由模型驱动机械臂执行任务",
                "status": "available",
            },
            {
                "key": "diagnostics",
                "title": "平台与诊断",
                "description": "检查深度相机、USBFS、Jetson 平台并生成脱敏诊断包",
                "status": "current",
            },
        ],
        "job_counts": counts,
        "recent_jobs": jobs,
    }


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
    return dialout_gid in {os.getegid(), *os.getgroups()}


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
    profiles = await asyncio.to_thread(repository.list_canonical)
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


@router.post(
    "/hardware/profiles/{profile_id}/rename",
    response_model=HardwareProfileRead,
    tags=["硬件设置"],
)
async def rename_hardware_profile(
    profile_id: str,
    payload: HardwareProfileRename,
    repository: HardwareRepositoryDependency,
) -> dict[str, object]:
    return await asyncio.to_thread(repository.rename, profile_id, payload.name)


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
    blockers: list[str] = []
    warnings: list[str] = []
    resolved_ports = {
        "leader": str(profile["leader_port"]),
        "follower": str(profile["follower_port"]),
    }
    try:
        resolved_profile = await asyncio.to_thread(resolve_profile_ports, profile)
        resolved_ports = {
            "leader": str(resolved_profile["leader_port"]),
            "follower": str(resolved_profile["follower_port"]),
        }
        for role in ("leader", "follower"):
            if resolved_ports[role] != str(profile[f"{role}_port"]):
                saved_port = profile[f"{role}_port"]
                warnings.append(
                    f"{role.title()} 已按 USB 序列号从 {saved_port} 重映射到 {resolved_ports[role]}"
                )
    except HardwarePreflightError as exc:
        blockers.append(str(exc))
    if not _has_dialout_permission():
        blockers.append("当前用户尚未加入 dialout 组")
    if not settings.hardware_writes_enabled:
        warnings.append("后端仍在只读模式；真实动作需要显式启用硬件写入")
    return {
        "profile": profile,
        "resolved_ports": resolved_ports,
        "ready": not blockers,
        "hardware_writes_enabled": settings.hardware_writes_enabled,
        "blockers": blockers,
        "warnings": warnings,
    }


@router.get(
    "/hardware/profiles/{profile_id}/progress",
    response_model=HardwareProgressResponse,
    tags=["硬件设置"],
)
async def hardware_progress(
    profile_id: str,
    hardware_repository: HardwareRepositoryDependency,
    jobs_repository: RepositoryDependency,
    calibration_store: CalibrationStoreDependency,
) -> dict[str, object]:
    profile = await asyncio.to_thread(hardware_repository.get, profile_id)
    equivalent_profiles = await asyncio.to_thread(
        hardware_repository.equivalent_profiles, profile_id
    )
    equivalent_ids = {str(item["id"]) for item in equivalent_profiles}
    jobs = await asyncio.to_thread(jobs_repository.list_jobs, limit=200)
    profile_jobs = [
        job
        for job in jobs
        if str(job["parameters"].get("profile_id")) in equivalent_ids
    ]
    calibration_files = {
        role: await asyncio.to_thread(
            calibration_store.inspect,
            profile,
            role,
            equivalent_profiles,
        )
        for role in ("leader", "follower")
    }
    checkpoints = []
    for operation, role in (
        ("setup_motors", "leader"),
        ("setup_motors", "follower"),
        ("calibrate", "leader"),
        ("calibrate", "follower"),
        ("teleoperate", None),
    ):
        kinds = (
            {"so101_calibrate", "so101_numeric_calibrate"}
            if operation == "calibrate"
            else {f"so101_{operation}"}
        )
        latest = next(
            (
                job
                for job in profile_jobs
                if job["kind"] in kinds and job["parameters"].get("role") == role
            ),
            None,
        )
        successful = next(
            (
                job
                for job in profile_jobs
                if job["kind"] in kinds
                and job["parameters"].get("role") == role
                and job["state"] == "succeeded"
            ),
            None,
        )
        calibration_file = calibration_files.get(role) if operation == "calibrate" else None
        completed = bool(successful)
        if operation == "calibrate":
            completed = calibration_file is not None
        elif operation == "setup_motors" and role is not None:
            completed = completed or calibration_files.get(role) is not None
        checkpoints.append(
            {
                "operation": operation,
                "role": role,
                "completed": completed,
                "latest_job": latest,
                "calibration_file": (
                    calibration_file.to_dict() if calibration_file is not None else None
                ),
            }
        )
    return {"profile_id": profile_id, "checkpoints": checkpoints}


def _require_hardware_action(
    *,
    settings: Settings,
    profile: dict[str, object],
    confirmed: bool,
) -> dict[str, object]:
    if not confirmed:
        raise HardwareWriteDisabledError("未确认本次真实硬件操作")
    if not settings.hardware_writes_enabled:
        raise HardwareWriteDisabledError("后端当前处于只读模式")
    if not _has_dialout_permission():
        raise HardwarePreflightError("当前用户尚未加入 dialout 组")
    return resolve_profile_ports(profile)


def _require_completed_checkpoint(
    repository: JobRepository,
    *,
    profile_id: str,
    operation: str,
    role: str,
) -> None:
    accepted_kinds = (
        {"so101_calibrate", "so101_numeric_calibrate"}
        if operation == "calibrate"
        else {f"so101_{operation}"}
    )
    completed = any(
        job["kind"] in accepted_kinds
        and job["state"] == "succeeded"
        and job["parameters"].get("profile_id") == profile_id
        and job["parameters"].get("role") == role
        for job in repository.list_jobs(limit=200)
    )
    if not completed:
        labels = {"setup_motors": "舵机 ID 初始化", "calibrate": "整臂校准"}
        raise HardwarePreflightError(f"{role.title()} 尚未完成{labels[operation]}")


def _require_valid_calibration(
    calibration_store: CalibrationStore,
    hardware_repository: HardwareProfileRepository,
    *,
    profile: dict[str, object],
    role: ArmRole,
) -> CalibrationFile:
    equivalent_profiles = hardware_repository.equivalent_profiles(str(profile["id"]))
    calibration = calibration_store.inspect(
        profile,
        role,
        equivalent_profiles,
    )
    if calibration is None:
        raise HardwarePreflightError(f"{role.title()} 尚无有效校准文件")
    return calibration


def _require_calibration_prerequisite(
    repository: JobRepository,
    *,
    profile_id: str,
    role: str,
    confirm_motors_initialized: bool,
) -> None:
    if confirm_motors_initialized:
        return
    _require_completed_checkpoint(
        repository,
        profile_id=profile_id,
        operation="setup_motors",
        role=role,
    )


@router.post(
    "/hardware/jobs/setup-motors",
    response_model=JobRead,
    status_code=201,
    tags=["硬件设置"],
)
async def start_motor_setup(
    payload: HardwareJobStart,
    repository: HardwareRepositoryDependency,
    coordinator: CoordinatorDependency,
    settings: SettingsDependency,
) -> dict[str, object]:
    if payload.role is None:
        raise HardwarePreflightError("舵机初始化必须选择 Leader 或 Follower")
    profile = await asyncio.to_thread(repository.get, payload.profile_id)
    resolved_profile = await asyncio.to_thread(
        _require_hardware_action,
        settings=settings,
        profile=profile,
        confirmed=payload.confirm_safety,
    )
    return await asyncio.to_thread(
        coordinator.create_hardware_job,
        operation="setup_motors",
        profile=resolved_profile,
        role=payload.role,
    )


@router.post(
    "/hardware/jobs/numeric-calibration",
    response_model=JobRead,
    status_code=201,
    tags=["校准"],
)
async def start_numeric_calibration(
    payload: HardwareJobStart,
    repository: HardwareRepositoryDependency,
    coordinator: CoordinatorDependency,
    jobs_repository: RepositoryDependency,
    calibration_store: CalibrationStoreDependency,
    settings: SettingsDependency,
) -> dict[str, object]:
    if payload.role is None:
        raise HardwarePreflightError("数值校准必须选择 Leader 或 Follower")
    profile = await asyncio.to_thread(repository.get, payload.profile_id)
    resolved_profile = await asyncio.to_thread(
        _require_hardware_action,
        settings=settings,
        profile=profile,
        confirmed=payload.confirm_safety,
    )
    equivalent_profiles = await asyncio.to_thread(
        repository.equivalent_profiles, payload.profile_id
    )
    existing_calibration = await asyncio.to_thread(
        calibration_store.inspect,
        profile,
        payload.role,
        equivalent_profiles,
    )
    if existing_calibration is None:
        await asyncio.to_thread(
            _require_calibration_prerequisite,
            jobs_repository,
            profile_id=payload.profile_id,
            role=payload.role,
            confirm_motors_initialized=payload.confirm_motors_initialized,
        )
    return await asyncio.to_thread(
        coordinator.create_hardware_job,
        operation="numeric_calibrate",
        profile=resolved_profile,
        role=payload.role,
    )


@router.post(
    "/hardware/jobs/teleoperate",
    response_model=JobRead,
    status_code=201,
    tags=["遥操作"],
)
async def start_teleoperation(
    payload: HardwareJobStart,
    repository: HardwareRepositoryDependency,
    coordinator: CoordinatorDependency,
    calibration_store: CalibrationStoreDependency,
    settings: SettingsDependency,
) -> dict[str, object]:
    profile = await asyncio.to_thread(repository.get, payload.profile_id)
    resolved_profile = await asyncio.to_thread(
        _require_hardware_action,
        settings=settings,
        profile=profile,
        confirmed=payload.confirm_safety,
    )
    for role in ("leader", "follower"):
        await asyncio.to_thread(
            _require_valid_calibration,
            calibration_store,
            repository,
            profile=profile,
            role=role,
        )
    return await asyncio.to_thread(
        coordinator.create_hardware_job,
        operation="teleoperate",
        profile=resolved_profile,
    )


@router.post(
    "/jobs/{job_id}/input",
    response_model=JobRead,
    tags=["任务"],
)
async def send_job_input(
    job_id: str,
    payload: HardwareJobInput,
    coordinator: CoordinatorDependency,
) -> dict[str, object]:
    return await asyncio.to_thread(coordinator.send_input, job_id, payload.action)


@router.post(
    "/jobs/{job_id}/numeric-calibration",
    response_model=JobRead,
    tags=["校准"],
)
async def send_numeric_calibration_command(
    job_id: str,
    payload: NumericCalibrationCommand,
    coordinator: CoordinatorDependency,
) -> dict[str, object]:
    return await asyncio.to_thread(
        coordinator.send_numeric_calibration_command,
        job_id,
        payload.model_dump(exclude_none=True),
    )


@router.get(
    "/jobs/{job_id}/numeric-calibration/live",
    response_model=NumericCalibrationLiveRead,
    tags=["校准"],
)
async def get_numeric_calibration_live(
    job_id: str,
    coordinator: CoordinatorDependency,
) -> dict[str, object]:
    return await asyncio.to_thread(
        coordinator.get_numeric_calibration_live,
        job_id,
    )


@router.get(
    "/hardware/cameras",
    response_model=CameraConfigListResponse,
    tags=["相机"],
)
async def list_camera_configs(
    repository: CameraRepositoryDependency,
    hardware_repository: HardwareRepositoryDependency,
    profile_id: str | None = None,
) -> dict[str, object]:
    if profile_id is None:
        items = await asyncio.to_thread(repository.list)
    else:
        equivalents = await asyncio.to_thread(
            hardware_repository.equivalent_profiles, profile_id
        )
        equivalent_ids = {str(item["id"]) for item in equivalents}
        items = [
            item
            for item in await asyncio.to_thread(repository.list)
            if str(item["profile_id"]) in equivalent_ids
        ]
    return {"items": items}


@router.get(
    "/hardware/cameras/discovery",
    response_model=CameraDiscoveryResponse,
    tags=["相机"],
)
async def discover_camera_backends() -> dict[str, object]:
    return await asyncio.to_thread(camera_backend_report)


@router.post(
    "/hardware/cameras",
    response_model=CameraConfigRead,
    status_code=201,
    tags=["相机"],
)
async def create_camera_config(
    payload: CameraConfigCreate,
    repository: CameraRepositoryDependency,
) -> dict[str, object]:
    return await asyncio.to_thread(repository.create, **payload.model_dump())


@router.post(
    "/hardware/cameras/probe",
    response_model=CameraProbeResponse,
    tags=["相机"],
)
async def probe_camera(
    payload: CameraProbeRequest,
    preview: CameraPreviewDependency,
) -> dict[str, object]:
    return await asyncio.to_thread(preview.probe, payload.model_dump())


@router.get("/hardware/cameras/{camera_id}/preview.mjpg", tags=["相机"])
async def preview_camera(
    camera_id: str,
    repository: CameraRepositoryDependency,
    preview: CameraPreviewDependency,
) -> StreamingResponse:
    config = await asyncio.to_thread(repository.get, camera_id)
    return StreamingResponse(
        preview.mjpeg(config),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-store"},
    )


@router.get(
    "/capture/recipes",
    response_model=CaptureRecipeListResponse,
    tags=["数据采集"],
)
async def list_capture_recipes(
    repository: CaptureRepositoryDependency,
    hardware_repository: HardwareRepositoryDependency,
    profile_id: str | None = None,
) -> dict[str, object]:
    if profile_id is None:
        return {"items": await asyncio.to_thread(repository.list)}
    equivalents = await asyncio.to_thread(
        hardware_repository.equivalent_profiles, profile_id
    )
    equivalent_ids = {str(item["id"]) for item in equivalents}
    items = [
        item
        for item in await asyncio.to_thread(repository.list)
        if str(item["profile_id"]) in equivalent_ids
    ]
    return {"items": items}


@router.post(
    "/capture/recipes",
    response_model=CaptureRecipeRead,
    status_code=201,
    tags=["数据采集"],
)
async def create_capture_recipe(
    payload: CaptureRecipeCreate,
    repository: CaptureRepositoryDependency,
    hardware_repository: HardwareRepositoryDependency,
) -> dict[str, object]:
    values = payload.model_dump()
    validate_capture_recipe(values)
    equivalents = await asyncio.to_thread(
        hardware_repository.equivalent_profiles, payload.profile_id
    )
    return await asyncio.to_thread(
        repository.create,
        equivalent_profile_ids={str(item["id"]) for item in equivalents},
        **values,
    )


@router.get(
    "/capture/recipes/{recipe_id}/estimate",
    response_model=CaptureEstimateResponse,
    tags=["数据采集"],
)
async def estimate_capture(
    recipe_id: str,
    recipes: CaptureRepositoryDependency,
    cameras: CameraRepositoryDependency,
    datasets: DatasetIndexDependency,
) -> dict[str, object]:
    recipe = await asyncio.to_thread(recipes.get, recipe_id)
    camera_configs = [
        await asyncio.to_thread(cameras.get, str(camera_id)) for camera_id in recipe["camera_ids"]
    ]
    estimated = estimate_capture_bytes(
        cameras=camera_configs,
        episode_count=int(recipe["episode_count"]),
        episode_duration_s=int(recipe["episode_duration_s"]),
        fps=int(recipe["fps"]),
    )
    available = await asyncio.to_thread(datasets.disk_free_bytes)
    return {
        "estimated_bytes": estimated,
        "available_bytes": available,
        "enough_space": available >= estimated,
        "basis": "按分辨率、帧率和时长保守估算，并预留 50% 编码与元数据余量",
    }


def _hugging_face_status() -> dict[str, object]:
    if importlib.util.find_spec("huggingface_hub") is None:
        return {
            "package_available": False,
            "authenticated": False,
            "token_source": "none",
            "note": "当前环境未安装 Hugging Face Hub 客户端",
        }
    from huggingface_hub import get_token

    authenticated = bool(get_token())
    return {
        "package_available": True,
        "authenticated": authenticated,
        "token_source": "environment_or_cache" if authenticated else "none",
        "note": "已检测到本地登录凭据" if authenticated else "尚未检测到本地登录凭据",
    }


@router.get(
    "/capture/hugging-face/status",
    response_model=HuggingFaceStatusResponse,
    tags=["数据采集"],
)
async def hugging_face_status() -> dict[str, object]:
    return await asyncio.to_thread(_hugging_face_status)


@router.get("/datasets", response_model=DatasetListResponse, tags=["数据集"])
async def list_datasets(index: DatasetIndexDependency) -> dict[str, object]:
    return {"items": await asyncio.to_thread(index.list)}


@router.get("/datasets/{dataset_id}", response_model=DatasetRead, tags=["数据集"])
async def get_dataset(dataset_id: str, index: DatasetIndexDependency) -> dict[str, object]:
    return await asyncio.to_thread(index.get, dataset_id)


@router.get(
    "/datasets/{dataset_id}/episodes",
    response_model=EpisodeListResponse,
    tags=["数据质检"],
)
async def list_dataset_episodes(
    dataset_id: str,
    inspection: DatasetInspectionDependency,
) -> dict[str, object]:
    return await asyncio.to_thread(inspection.list_episodes, dataset_id)


@router.post(
    "/datasets/{dataset_id}/episodes/{episode_index}/review",
    response_model=EpisodeRead,
    tags=["数据质检"],
)
async def review_dataset_episode(
    dataset_id: str,
    episode_index: int,
    payload: EpisodeReviewCreate,
    inspection: DatasetInspectionDependency,
) -> dict[str, object]:
    return await asyncio.to_thread(
        inspection.review_episode,
        dataset_id,
        episode_index,
        label=payload.label,
        note=payload.note,
    )


@router.get(
    "/datasets/{dataset_id}/episodes/{episode_index}/timeline",
    response_model=EpisodeTimelineResponse,
    tags=["数据质检"],
)
async def get_episode_timeline(
    dataset_id: str,
    episode_index: int,
    inspection: DatasetInspectionDependency,
    max_points: Annotated[int, Query(ge=50, le=2000)] = 600,
) -> dict[str, object]:
    return await asyncio.to_thread(
        inspection.timeline,
        dataset_id,
        episode_index,
        max_points,
    )


@router.get(
    "/datasets/{dataset_id}/episodes/{episode_index}/video",
    tags=["数据质检"],
)
async def get_episode_video(
    dataset_id: str,
    episode_index: int,
    key: str,
    inspection: DatasetInspectionDependency,
) -> FileResponse:
    path = await asyncio.to_thread(inspection.video_file, dataset_id, episode_index, key)
    return FileResponse(path, media_type="video/mp4", filename=None)


@router.get(
    "/datasets/{dataset_id}/schema",
    response_model=DatasetSchemaResponse,
    tags=["数据质检"],
)
async def inspect_dataset_schema(
    dataset_id: str,
    inspection: DatasetInspectionDependency,
) -> dict[str, object]:
    return await asyncio.to_thread(inspection.schema_report, dataset_id)


@router.post(
    "/datasets/{dataset_id}/derive",
    response_model=JobRead,
    status_code=201,
    tags=["数据质检"],
)
async def derive_dataset(
    dataset_id: str,
    payload: DerivedDatasetCreate,
    index: DatasetIndexDependency,
    inspection: DatasetInspectionDependency,
    coordinator: CoordinatorDependency,
) -> dict[str, object]:
    if not payload.confirm_exclusions:
        raise UnsafeCaptureConfigurationError("创建派生数据集前必须确认未选中的 episode 会被排除")
    source = await asyncio.to_thread(index.get, dataset_id)
    if source["status"] not in {"ready", "uploaded", "interrupted"}:
        raise UnsafeCaptureConfigurationError("来源数据集仍在写入或不可读取，暂时不能创建派生数据集")
    if payload.repo_id == source["repo_id"]:
        raise UnsafeCaptureConfigurationError("派生数据集必须使用新的数据集标识")
    listing = await asyncio.to_thread(inspection.list_episodes, dataset_id)
    include = set(payload.include_labels)
    items = listing["items"]
    kept = [int(item["episode_index"]) for item in items if item["label"] in include]
    excluded = [int(item["episode_index"]) for item in items if item["label"] not in include]
    if not kept:
        raise UnsafeCaptureConfigurationError("当前标签选择没有保留任何 episode")
    if not excluded:
        raise UnsafeCaptureConfigurationError("所有 episode 都被保留，无需创建内容相同的派生数据集")
    report = await asyncio.to_thread(inspection.schema_report, dataset_id)
    if not report["compatible"]:
        raise UnsafeCaptureConfigurationError("来源数据集 schema 未通过检查，不能创建派生数据集")
    derivation = {
        "operation": "quality_filter",
        "source_dataset_id": dataset_id,
        "included_labels": sorted(include),
        "kept_source_episodes": kept,
        "excluded_source_episodes": excluded,
    }
    target = await asyncio.to_thread(
        index.create_derived,
        source=source,
        repo_id=payload.repo_id,
        derivation=derivation,
    )
    try:
        return await asyncio.to_thread(
            coordinator.create_derived_dataset_job,
            source=source,
            target=target,
            kept_episodes=kept,
            excluded_episodes=excluded,
        )
    except Exception as exc:
        await asyncio.to_thread(
            index.update,
            str(target["id"]),
            status="failed",
            last_error=repr(exc),
        )
        raise


def _replay_preflight_report(
    *,
    dataset_id: str,
    profile_id: str,
    inspection: DatasetInspectionService,
    profile: dict[str, object],
    equivalent_profiles: list[dict[str, object]],
    calibration_store: CalibrationStore,
) -> dict[str, object]:
    report = inspection.schema_report(dataset_id)
    checks = list(report["checks"])
    equivalent_ids = {str(item["id"]) for item in equivalent_profiles}
    profile_matches = str(report["profile_id"]) in equivalent_ids
    checks.append(
        {
            "code": "profile.match",
            "title": "硬件配置来源",
            "passed": profile_matches,
            "summary": "与采集时硬件配置一致" if profile_matches else "所选配置不是采集时使用的配置",
        }
    )
    for role in ("leader", "follower"):
        completed = calibration_store.inspect(
            profile,
            role,
            equivalent_profiles,
        )
        checks.append(
            {
                "code": f"calibration.{role}",
                "title": f"{role.title()} 校准记录",
                "passed": completed is not None,
                "summary": "有效校准文件存在" if completed else "尚无有效校准文件",
            }
        )
    report["checks"] = checks
    report["compatible"] = all(bool(check["passed"]) for check in checks)
    return report


@router.get(
    "/datasets/{dataset_id}/replay-preflight",
    response_model=DatasetSchemaResponse,
    tags=["真机回放"],
)
async def replay_preflight(
    dataset_id: str,
    profile_id: str,
    inspection: DatasetInspectionDependency,
    hardware: HardwareRepositoryDependency,
    calibration_store: CalibrationStoreDependency,
) -> dict[str, object]:
    profile = await asyncio.to_thread(hardware.get, profile_id)
    equivalent_profiles = await asyncio.to_thread(
        hardware.equivalent_profiles, profile_id
    )
    return await asyncio.to_thread(
        _replay_preflight_report,
        dataset_id=dataset_id,
        profile_id=profile_id,
        inspection=inspection,
        profile=profile,
        equivalent_profiles=equivalent_profiles,
        calibration_store=calibration_store,
    )


@router.post(
    "/hardware/jobs/replay",
    response_model=JobRead,
    status_code=201,
    tags=["真机回放"],
)
async def start_replay(
    payload: ReplayStart,
    index: DatasetIndexDependency,
    inspection: DatasetInspectionDependency,
    hardware: HardwareRepositoryDependency,
    calibration_store: CalibrationStoreDependency,
    coordinator: CoordinatorDependency,
    settings: SettingsDependency,
) -> dict[str, object]:
    dataset = await asyncio.to_thread(index.get, payload.dataset_id)
    if dataset["status"] not in {"ready", "uploaded", "interrupted"}:
        raise UnsafeCaptureConfigurationError("数据集当前不是可回放状态")
    listing = await asyncio.to_thread(inspection.list_episodes, payload.dataset_id)
    episode = next(
        (item for item in listing["items"] if item["episode_index"] == payload.episode_index),
        None,
    )
    if episode is None:
        raise UnsafeCaptureConfigurationError("回放 episode 编号超出范围")
    if episode["label"] != "keep":
        raise UnsafeCaptureConfigurationError("只有明确标记为“保留”的 episode 才能真机回放")
    profile = await asyncio.to_thread(hardware.get, payload.profile_id)
    equivalent_profiles = await asyncio.to_thread(
        hardware.equivalent_profiles, payload.profile_id
    )
    report = await asyncio.to_thread(
        _replay_preflight_report,
        dataset_id=payload.dataset_id,
        profile_id=payload.profile_id,
        inspection=inspection,
        profile=profile,
        equivalent_profiles=equivalent_profiles,
        calibration_store=calibration_store,
    )
    if not report["compatible"]:
        raise UnsafeCaptureConfigurationError("schema、硬件来源或校准检查未通过，已阻止回放")
    resolved_profile = await asyncio.to_thread(
        _require_hardware_action,
        settings=settings,
        profile=profile,
        confirmed=payload.confirm_safety,
    )
    return await asyncio.to_thread(
        coordinator.create_replay_job,
        profile=resolved_profile,
        dataset=dataset,
        episode_index=payload.episode_index,
    )


def _wandb_status() -> dict[str, object]:
    package_available = importlib.util.find_spec("wandb") is not None
    env_authenticated = bool(os.environ.get("WANDB_API_KEY"))
    netrc_path = Path.home() / ".netrc"
    cache_authenticated = False
    if netrc_path.is_file():
        try:
            cache_authenticated = "api.wandb.ai" in netrc_path.read_text(encoding="utf-8")
        except OSError:
            cache_authenticated = False
    authenticated = package_available and (env_authenticated or cache_authenticated)
    return {
        "package_available": package_available,
        "authenticated": authenticated,
        "token_source": "environment_or_cache" if authenticated else "none",
        "note": (
            "已检测到本地 W&B 登录凭据"
            if authenticated
            else "未检测到 W&B 本地登录凭据"
            if package_available
            else "当前环境未安装 W&B"
        ),
    }


@router.get("/training/integrations/wandb", response_model=IntegrationStatusResponse, tags=["训练"])
async def wandb_status() -> dict[str, object]:
    return await asyncio.to_thread(_wandb_status)


@router.get("/policies", response_model=PolicyListResponse, tags=["训练"])
async def list_policies() -> dict[str, object]:
    return {"items": await asyncio.to_thread(policy_catalog)}


@router.get(
    "/training/resources",
    response_model=TrainingResourceResponse,
    tags=["训练"],
)
async def training_resources(
    policy_type: str,
    device: str = "cuda",
) -> dict[str, object]:
    if device not in {"cuda", "cpu"}:
        raise UnsafeTrainingConfigurationError("训练设备只允许 cuda 或 cpu")
    return await asyncio.to_thread(training_resource_report, policy_type, device)


@router.get(
    "/training/recipes",
    response_model=TrainingRecipeListResponse,
    tags=["训练"],
)
async def list_training_recipes(
    recipes: TrainingRepositoryDependency,
    dataset_id: str | None = None,
) -> dict[str, object]:
    return {"items": await asyncio.to_thread(recipes.list, dataset_id)}


@router.post(
    "/training/recipes",
    response_model=TrainingRecipeRead,
    status_code=201,
    tags=["训练"],
)
async def create_training_recipe(
    payload: TrainingRecipeCreate,
    recipes: TrainingRepositoryDependency,
    datasets: DatasetIndexDependency,
) -> dict[str, object]:
    await asyncio.to_thread(datasets.get, payload.dataset_id)
    return await asyncio.to_thread(recipes.create, **payload.model_dump())


def _training_dataset_report(
    dataset_id: str,
    inspection: DatasetInspectionService,
    datasets: DatasetIndex,
) -> dict[str, object]:
    dataset = datasets.get(dataset_id)
    report = inspection.schema_report(dataset_id)
    checks = list(report["checks"])
    readable = dataset["status"] in {"ready", "uploaded"}
    checks.append(
        {
            "code": "training.dataset_state",
            "title": "数据集写入状态",
            "passed": readable,
            "summary": "数据集已经完整写入" if readable else "数据集尚未完成或曾被中断",
        }
    )
    listing = inspection.list_episodes(dataset_id)
    items = listing["items"]
    derivation = dataset.get("derivation")
    filtered_copy = isinstance(derivation, dict) and derivation.get("operation") == "quality_filter"
    reviewed = bool(items) and all(item["label"] == "keep" for item in items)
    checks.append(
        {
            "code": "training.quality_review",
            "title": "训练数据质检",
            "passed": filtered_copy or reviewed,
            "summary": (
                "这是带筛选来源记录的派生数据集"
                if filtered_copy
                else "全部 episode 已明确标记为保留"
                if reviewed
                else "请先完成所有 episode 质检，或创建筛选后的派生数据集"
            ),
        }
    )
    report["checks"] = checks
    report["compatible"] = all(bool(check["passed"]) for check in checks)
    return report


@router.get(
    "/datasets/{dataset_id}/training-preflight",
    response_model=DatasetSchemaResponse,
    tags=["训练"],
)
async def training_dataset_preflight(
    dataset_id: str,
    inspection: DatasetInspectionDependency,
    datasets: DatasetIndexDependency,
) -> dict[str, object]:
    return await asyncio.to_thread(_training_dataset_report, dataset_id, inspection, datasets)


@router.post(
    "/training/jobs",
    response_model=JobRead,
    status_code=201,
    tags=["训练"],
)
async def start_training(
    payload: TrainingStart,
    recipes: TrainingRepositoryDependency,
    datasets: DatasetIndexDependency,
    inspection: DatasetInspectionDependency,
    models: ModelIndexDependency,
    coordinator: CoordinatorDependency,
) -> dict[str, object]:
    if not payload.confirm_resources:
        raise UnsafeTrainingConfigurationError("开始训练前必须确认资源和输出位置")
    recipe = await asyncio.to_thread(recipes.get, payload.recipe_id)
    dataset = await asyncio.to_thread(datasets.get, str(recipe["dataset_id"]))
    dataset_report, resources = await asyncio.gather(
        asyncio.to_thread(
            _training_dataset_report,
            str(dataset["id"]),
            inspection,
            datasets,
        ),
        asyncio.to_thread(
            training_resource_report,
            str(recipe["policy_type"]),
            str(recipe["device"]),
        ),
    )
    if not dataset_report["compatible"]:
        raise UnsafeTrainingConfigurationError("数据格式或质检状态未通过训练前检查")
    if not resources["ready"]:
        raise UnsafeTrainingConfigurationError("当前计算资源不满足所选训练配置")
    if recipe["push_to_hub"] and not _hugging_face_status()["authenticated"]:
        raise UnsafeTrainingConfigurationError("启用模型上传前必须先在本机登录 Hugging Face")
    if recipe["wandb_enabled"] and not _wandb_status()["authenticated"]:
        raise UnsafeTrainingConfigurationError("启用 W&B 前必须先在本机完成登录")
    model = await asyncio.to_thread(models.create, recipe=recipe, dataset=dataset)
    try:
        return await asyncio.to_thread(
            coordinator.create_training_job,
            recipe=recipe,
            dataset=dataset,
            model=model,
        )
    except Exception as exc:
        await asyncio.to_thread(
            models.update,
            str(model["id"]),
            status="failed",
            last_error=repr(exc),
        )
        raise


@router.get("/models", response_model=ModelListResponse, tags=["模型"])
async def list_models(models: ModelIndexDependency) -> dict[str, object]:
    return {"items": await asyncio.to_thread(models.list)}


@router.get("/models/{model_id}", response_model=ModelRead, tags=["模型"])
async def get_model(model_id: str, models: ModelIndexDependency) -> dict[str, object]:
    return await asyncio.to_thread(models.get, model_id)


@router.post(
    "/models/{model_id}/resume",
    response_model=JobRead,
    status_code=201,
    tags=["模型"],
)
async def resume_training(
    model_id: str,
    payload: ModelResume,
    models: ModelIndexDependency,
    recipes: TrainingRepositoryDependency,
    datasets: DatasetIndexDependency,
    coordinator: CoordinatorDependency,
) -> dict[str, object]:
    if not payload.confirm_resources:
        raise UnsafeTrainingConfigurationError("恢复训练前必须重新确认计算资源")
    model = await asyncio.to_thread(models.get, model_id)
    if model["status"] not in {"interrupted", "failed"}:
        raise UnsafeTrainingConfigurationError("只有中断或失败且已有检查点的训练可以恢复")
    checkpoint = await asyncio.to_thread(models.latest_checkpoint, model_id)
    recipe = await asyncio.to_thread(recipes.get, str(model["training_recipe_id"]))
    dataset = await asyncio.to_thread(datasets.get, str(model["dataset_id"]))
    resources = await asyncio.to_thread(
        training_resource_report,
        str(recipe["policy_type"]),
        str(recipe["device"]),
    )
    if not resources["ready"]:
        raise UnsafeTrainingConfigurationError("当前计算资源不满足恢复训练要求")
    return await asyncio.to_thread(
        coordinator.create_training_job,
        recipe=recipe,
        dataset=dataset,
        model=model,
        resume_config=str(checkpoint / "train_config.json"),
    )


def _inference_preflight_report(
    *,
    model_id: str,
    profile_id: str,
    models: ModelIndex,
    datasets: DatasetIndex,
    inspection: DatasetInspectionService,
    profile: dict[str, object],
    equivalent_profiles: list[dict[str, object]],
    calibration_store: CalibrationStore,
) -> dict[str, object]:
    model = models.get(model_id)
    source = datasets.get(str(model["dataset_id"]))
    report = inspection.schema_report(str(source["id"]))
    checks = list(report["checks"])
    checks.append(
        {
            "code": "inference.model_state",
            "title": "模型检查点",
            "passed": model["status"] in {"ready", "uploaded"},
            "summary": "模型已有完整检查点"
            if model["status"] in {"ready", "uploaded"}
            else "模型尚未完成训练",
        }
    )
    try:
        models.latest_checkpoint(model_id)
        checkpoint_ready = True
    except UnsafeTrainingConfigurationError:
        checkpoint_ready = False
    checks.append(
        {
            "code": "inference.checkpoint_files",
            "title": "检查点文件",
            "passed": checkpoint_ready,
            "summary": "配置和权重文件存在" if checkpoint_ready else "检查点配置或权重不完整",
        }
    )
    equivalent_ids = {str(item["id"]) for item in equivalent_profiles}
    profile_matches = str(model["profile_id"]) in equivalent_ids
    checks.append(
        {
            "code": "inference.profile",
            "title": "采集硬件来源",
            "passed": profile_matches,
            "summary": "与训练数据使用相同硬件配置" if profile_matches else "所选硬件不是训练数据的来源",
        }
    )
    calibrated = calibration_store.inspect(
        profile,
        "follower",
        equivalent_profiles,
    )
    checks.append(
        {
            "code": "inference.calibration",
            "title": "Follower 校准记录",
            "passed": calibrated is not None,
            "summary": "Follower 有效校准文件存在"
            if calibrated
            else "没有找到有效的 Follower 校准文件",
        }
    )
    report["profile_id"] = profile_id
    report["checks"] = checks
    report["compatible"] = all(bool(check["passed"]) for check in checks)
    return report


@router.get(
    "/models/{model_id}/inference-preflight",
    response_model=DatasetSchemaResponse,
    tags=["推理"],
)
async def inference_preflight(
    model_id: str,
    profile_id: str,
    models: ModelIndexDependency,
    datasets: DatasetIndexDependency,
    inspection: DatasetInspectionDependency,
    hardware: HardwareRepositoryDependency,
    calibration_store: CalibrationStoreDependency,
) -> dict[str, object]:
    profile = await asyncio.to_thread(hardware.get, profile_id)
    equivalent_profiles = await asyncio.to_thread(
        hardware.equivalent_profiles, profile_id
    )
    return await asyncio.to_thread(
        _inference_preflight_report,
        model_id=model_id,
        profile_id=profile_id,
        models=models,
        datasets=datasets,
        inspection=inspection,
        profile=profile,
        equivalent_profiles=equivalent_profiles,
        calibration_store=calibration_store,
    )


@router.post(
    "/inference/jobs",
    response_model=JobRead,
    status_code=201,
    tags=["推理"],
)
async def start_inference(
    payload: InferenceStart,
    models: ModelIndexDependency,
    inferences: InferenceIndexDependency,
    datasets: DatasetIndexDependency,
    inspection: DatasetInspectionDependency,
    hardware: HardwareRepositoryDependency,
    cameras: CameraRepositoryDependency,
    calibration_store: CalibrationStoreDependency,
    coordinator: CoordinatorDependency,
    settings: SettingsDependency,
) -> dict[str, object]:
    model = await asyncio.to_thread(models.get, payload.model_id)
    profile = await asyncio.to_thread(hardware.get, payload.profile_id)
    equivalent_profiles = await asyncio.to_thread(
        hardware.equivalent_profiles, payload.profile_id
    )
    report = await asyncio.to_thread(
        _inference_preflight_report,
        model_id=payload.model_id,
        profile_id=payload.profile_id,
        models=models,
        datasets=datasets,
        inspection=inspection,
        profile=profile,
        equivalent_profiles=equivalent_profiles,
        calibration_store=calibration_store,
    )
    if not report["compatible"]:
        raise UnsafeTrainingConfigurationError("模型、数据 schema、硬件来源或校准检查未通过")
    resolved_profile = await asyncio.to_thread(
        _require_hardware_action,
        settings=settings,
        profile=profile,
        confirmed=payload.confirm_safety,
    )
    source = await asyncio.to_thread(datasets.get, str(model["dataset_id"]))
    bindings = source.get("camera_bindings", [])
    camera_configs = [await asyncio.to_thread(cameras.get, str(binding["config_id"])) for binding in bindings]
    if not camera_configs:
        raise UnsafeTrainingConfigurationError("训练数据没有可复用的相机绑定")
    output_dataset = await asyncio.to_thread(
        datasets.create,
        recipe={
            "id": "inference-pending",
            "repo_id": payload.repo_id,
            "task": payload.task,
            "profile_id": payload.profile_id,
        },
    )
    inference = await asyncio.to_thread(
        inferences.create,
        model=model,
        profile_id=payload.profile_id,
        dataset_id=str(output_dataset["id"]),
        task=payload.task,
        num_episodes=payload.num_episodes,
        episode_duration_s=payload.episode_duration_s,
        reset_duration_s=payload.reset_duration_s,
    )
    output_dataset = await asyncio.to_thread(
        datasets.update,
        str(output_dataset["id"]),
        recipe_id=f"inference:{inference['id']}",
        camera_bindings=[
            {
                "config_id": camera["id"],
                "feature_key": f"observation.images.camera_{index}",
                "depth_feature_key": (
                    f"observation.images.camera_{index}_depth" if camera.get("use_depth") else None
                ),
                "name": camera["name"],
                "backend": camera.get("backend", "opencv"),
                "path": camera["path"],
                "device_id": camera.get("device_id"),
                "use_depth": camera.get("use_depth", False),
                "width": camera["width"],
                "height": camera["height"],
                "fps": camera["fps"],
            }
            for index, camera in enumerate(camera_configs, start=1)
        ],
        last_session_planned_episodes=payload.num_episodes,
    )
    checkpoint = await asyncio.to_thread(models.latest_checkpoint, payload.model_id)
    try:
        return await asyncio.to_thread(
            coordinator.create_inference_job,
            inference=inference,
            model=model,
            profile=resolved_profile,
            cameras=camera_configs,
            dataset=output_dataset,
            checkpoint=checkpoint,
        )
    except Exception as exc:
        await asyncio.to_thread(
            inferences.update,
            str(inference["id"]),
            status="failed",
            last_error=repr(exc),
        )
        await asyncio.to_thread(
            datasets.update,
            str(output_dataset["id"]),
            status="failed",
            last_error=repr(exc),
        )
        raise


@router.get("/inferences", response_model=InferenceListResponse, tags=["推理"])
async def list_inferences(inferences: InferenceIndexDependency) -> dict[str, object]:
    return {"items": await asyncio.to_thread(inferences.list)}


@router.get("/inferences/{inference_id}", response_model=InferenceRead, tags=["推理"])
async def get_inference(
    inference_id: str,
    inferences: InferenceIndexDependency,
) -> dict[str, object]:
    return await asyncio.to_thread(inferences.get, inference_id)


@router.post(
    "/inferences/{inference_id}/episodes/{episode_index}",
    response_model=InferenceRead,
    tags=["推理"],
)
async def record_inference_result(
    inference_id: str,
    episode_index: int,
    payload: InferenceResultCreate,
    inferences: InferenceIndexDependency,
) -> dict[str, object]:
    inference = await asyncio.to_thread(
        inferences.record_result,
        inference_id,
        episode_index,
        success=payload.success,
        note=payload.note,
    )
    if len(inference["results"]) >= int(inference["num_episodes"]):
        inference = await asyncio.to_thread(
            inferences.update,
            inference_id,
            status="completed",
        )
    return inference


@router.post(
    "/capture/jobs",
    response_model=JobRead,
    status_code=201,
    tags=["数据采集"],
)
async def start_capture(
    payload: CaptureStart,
    recipes: CaptureRepositoryDependency,
    hardware: HardwareRepositoryDependency,
    cameras: CameraRepositoryDependency,
    calibration_store: CalibrationStoreDependency,
    coordinator: CoordinatorDependency,
    datasets: DatasetIndexDependency,
    settings: SettingsDependency,
) -> dict[str, object]:
    recipe = await asyncio.to_thread(recipes.get, payload.recipe_id)
    profile = await asyncio.to_thread(hardware.get, str(recipe["profile_id"]))
    equivalent_profiles = await asyncio.to_thread(
        hardware.equivalent_profiles, str(profile["id"])
    )
    equivalent_profile_ids = {str(item["id"]) for item in equivalent_profiles}
    resolved_profile = await asyncio.to_thread(
        _require_hardware_action,
        settings=settings,
        profile=profile,
        confirmed=payload.confirm_safety,
    )
    for role in ("leader", "follower"):
        await asyncio.to_thread(
            _require_valid_calibration,
            calibration_store,
            hardware,
            profile=profile,
            role=role,
        )
    camera_configs = [
        await asyncio.to_thread(cameras.get, str(camera_id)) for camera_id in recipe["camera_ids"]
    ]
    for camera in camera_configs:
        await asyncio.to_thread(CameraPreviewService.validate_config, camera)
        if int(camera["fps"]) < int(recipe["fps"]):
            raise UnsafeCaptureConfigurationError(
                f"相机“{camera['name']}”配置为 {camera['fps']} FPS，低于采集配方的 {recipe['fps']} FPS"
            )
    estimate = estimate_capture_bytes(
        cameras=camera_configs,
        episode_count=int(recipe["episode_count"]),
        episode_duration_s=int(recipe["episode_duration_s"]),
        fps=int(recipe["fps"]),
    )
    if await asyncio.to_thread(datasets.disk_free_bytes) < estimate:
        raise UnsafeCaptureConfigurationError("磁盘剩余空间低于本次采集的保守估算值")
    if bool(recipe["push_to_hub"]) and not bool(_hugging_face_status()["authenticated"]):
        raise UnsafeCaptureConfigurationError("配方要求上传，但当前尚未登录 Hugging Face")

    camera_bindings = [
        {
            "config_id": camera["id"],
            "feature_key": f"observation.images.camera_{index}",
            "depth_feature_key": (
                f"observation.images.camera_{index}_depth" if camera.get("use_depth") else None
            ),
            "name": camera["name"],
            "backend": camera.get("backend", "opencv"),
            "path": camera["path"],
            "device_id": camera.get("device_id"),
            "use_depth": camera.get("use_depth", False),
            "width": camera["width"],
            "height": camera["height"],
            "fps": camera["fps"],
        }
        for index, camera in enumerate(camera_configs, start=1)
    ]

    if payload.mode == "new":
        if payload.dataset_id is not None:
            raise UnsafeCaptureConfigurationError("新建数据集时不要提交已有数据集 ID")
        dataset = await asyncio.to_thread(datasets.create, recipe=recipe)
        dataset = await asyncio.to_thread(
            datasets.update,
            str(dataset["id"]),
            camera_bindings=camera_bindings,
            last_session_planned_episodes=recipe["episode_count"],
            last_session_saved_episodes=0,
        )
    else:
        if payload.dataset_id is None:
            raise UnsafeCaptureConfigurationError("恢复采集时必须选择一个本地数据集")
        dataset = await asyncio.to_thread(datasets.get, payload.dataset_id)
        if dataset["status"] in {"preparing", "recording", "finalizing", "uploading"}:
            raise UnsafeCaptureConfigurationError("这个数据集当前仍有采集或写入任务")
        if (
            str(dataset["profile_id"]) not in equivalent_profile_ids
            or dataset["repo_id"] != recipe["repo_id"]
        ):
            raise UnsafeCaptureConfigurationError("恢复目标与配方的硬件配置或数据集标识不一致")
        if not (Path(str(dataset["root"])) / "meta" / "info.json").is_file():
            raise UnsafeCaptureConfigurationError("本地数据集缺少 LeRobot 元数据，不能安全恢复")
        dataset = await asyncio.to_thread(
            datasets.update,
            str(dataset["id"]),
            status="preparing",
            recipe_id=recipe["id"],
            task=recipe["task"],
            last_error=None,
            camera_bindings=camera_bindings,
            last_session_planned_episodes=recipe["episode_count"],
            last_session_saved_episodes=0,
        )
    try:
        return await asyncio.to_thread(
            coordinator.create_capture_job,
            profile=resolved_profile,
            recipe=recipe,
            cameras=camera_configs,
            dataset=dataset,
            mode=payload.mode,
        )
    except Exception as exc:
        await asyncio.to_thread(
            datasets.update,
            str(dataset["id"]),
            status="failed",
            last_error=repr(exc),
        )
        raise
