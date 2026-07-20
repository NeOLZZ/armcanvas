from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from armcanvas.domain.jobs import JobState


class ErrorResponse(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    suggested_actions: list[str] = Field(default_factory=list)
    trace_id: str


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str


class AppPathRead(BaseModel):
    data: str
    cache: str
    config: str
    database: str


class SystemInfoResponse(BaseModel):
    app_name: str
    app_version: str
    api_version: str
    mode: Literal["mock", "hardware"]
    hardware_writes_enabled: bool
    paths: AppPathRead


class CheckRead(BaseModel):
    code: str
    title: str
    status: Literal["pass", "warning", "fail", "info"]
    summary: str
    details: dict[str, Any] = Field(default_factory=dict)
    suggested_actions: list[str] = Field(default_factory=list)


class SerialDeviceRead(BaseModel):
    path: str
    accessible: bool
    description: str | None = None
    hardware_id: str | None = None
    serial_number: str | None = None


class CameraDeviceRead(BaseModel):
    path: str
    name: str
    accessible: bool


class DevicesRead(BaseModel):
    serial: list[SerialDeviceRead]
    cameras: list[CameraDeviceRead]
    camera_test: dict[str, Any] | None = None


class SystemReportResponse(BaseModel):
    schema_version: int
    generated_at: datetime
    system: dict[str, Any]
    paths: dict[str, str]
    checks: list[CheckRead]
    devices: DevicesRead
    lerobot_capabilities: dict[str, Any] | None = None


class CompatibilityResponse(BaseModel):
    supported_lerobot: str
    phase: str
    capabilities: dict[str, Any]


class MockJobCreate(BaseModel):
    title: str = Field(default="体验完整 Mock 教学流程", min_length=1, max_length=120)
    step_delay_ms: int = Field(default=450, ge=25, le=2000)


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: str
    title: str
    state: JobState
    progress: int
    message: str
    resource_keys: list[str]
    parameters: dict[str, Any]
    log_path: str
    last_event_sequence: int
    cancel_requested: bool
    error_code: str | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None


class JobListResponse(BaseModel):
    items: list[JobRead]
    total: int


class JobEventRead(BaseModel):
    sequence: int
    job_id: str
    kind: str
    level: Literal["info", "warning", "error"]
    message: str
    progress: int | None = None
    payload: dict[str, Any]
    created_at: datetime


class JobEventListResponse(BaseModel):
    items: list[JobEventRead]
    next_after: int


class DashboardStageRead(BaseModel):
    key: str
    title: str
    description: str
    status: Literal["current", "locked", "available"]


class DashboardResponse(BaseModel):
    phase: str
    phase_title: str
    safe_mode: bool
    stages: list[DashboardStageRead]
    job_counts: dict[str, int]
    recent_jobs: list[JobRead]


class HardwareSafetyConfirmations(BaseModel):
    workspace_clear: bool
    power_wiring_checked: bool
    voltage_checked: bool
    emergency_stop_ready: bool


class HardwareProfileCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    model: Literal["so101"] = "so101"
    leader_port: str = Field(min_length=5, max_length=240)
    follower_port: str = Field(min_length=5, max_length=240)
    leader_voltage: Literal[5] = 5
    follower_voltage: Literal[12] = 12
    safety_confirmations: HardwareSafetyConfirmations


class HardwareProfileRead(HardwareProfileCreate):
    id: str
    created_at: datetime
    updated_at: datetime


class HardwareProfileListResponse(BaseModel):
    items: list[HardwareProfileRead]


class SerialDiscoveryResponse(BaseModel):
    items: list[SerialDeviceRead]
    permission_group: str
    current_user_has_permission: bool


class HardwarePreflightResponse(BaseModel):
    profile: HardwareProfileRead
    ready: bool
    hardware_writes_enabled: bool
    blockers: list[str]
    warnings: list[str]
