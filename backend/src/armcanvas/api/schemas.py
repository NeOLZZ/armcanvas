from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from armcanvas.domain.jobs import JobState

_VIDEO_PATH = re.compile(r"^/dev/(?:video[0-9]+|v4l/by-id/[A-Za-z0-9._:+-]+)$")
_REALSENSE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:+ -]*$")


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


class NetworkRead(BaseModel):
    bind_host: str
    local_only: bool
    allowed_origins: list[str]
    authentication_enabled: bool


class SystemInfoResponse(BaseModel):
    app_name: str
    app_version: str
    api_version: str
    mode: Literal["hardware"]
    hardware_writes_enabled: bool
    paths: AppPathRead
    network: NetworkRead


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
    stable_path: str | None = None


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
    kit_variant: Literal["pro"] = "pro"
    leader_port: str = Field(min_length=5, max_length=240)
    follower_port: str = Field(min_length=5, max_length=240)
    leader_serial_number: str | None = Field(default=None, max_length=240)
    follower_serial_number: str | None = Field(default=None, max_length=240)
    leader_voltage: Literal[5] = 5
    follower_voltage: Literal[12] = 12
    safety_confirmations: HardwareSafetyConfirmations


class HardwareProfileRead(HardwareProfileCreate):
    id: str
    created_at: datetime
    updated_at: datetime
    reused: bool = False
    equivalent_profile_ids: list[str] = Field(default_factory=list)


class HardwareProfileRename(BaseModel):
    name: str = Field(min_length=1, max_length=120)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("硬件配置名称不能为空")
        return normalized


class HardwareProfileListResponse(BaseModel):
    items: list[HardwareProfileRead]


class SerialDiscoveryResponse(BaseModel):
    items: list[SerialDeviceRead]
    permission_group: str
    current_user_has_permission: bool


class HardwarePreflightResponse(BaseModel):
    profile: HardwareProfileRead
    resolved_ports: dict[str, str]
    ready: bool
    hardware_writes_enabled: bool
    blockers: list[str]
    warnings: list[str]


class HardwareJobStart(BaseModel):
    profile_id: str
    role: Literal["leader", "follower"] | None = None
    confirm_safety: bool
    confirm_motors_initialized: bool = False


class HardwareJobInput(BaseModel):
    action: Literal[
        "continue",
        "recalibrate",
        "begin_episode",
        "finish_episode",
        "discard_episode",
        "stop_session",
        "begin_replay",
        "stop_replay",
        "begin_inference",
        "stop_inference",
    ]


class NumericCalibrationEntry(BaseModel):
    motor: Literal[
        "shoulder_pan",
        "shoulder_lift",
        "elbow_flex",
        "wrist_flex",
        "wrist_roll",
        "gripper",
    ]
    midpoint_raw: int = Field(ge=0, le=4094)
    endpoint_a_raw: int = Field(ge=0, le=4095)
    endpoint_b_raw: int = Field(ge=0, le=4095)
    drive_mode: Literal[0] = 0


class NumericCalibrationLiveRead(BaseModel):
    job_id: str
    available: bool
    sequence: int = Field(ge=0)
    sampled_at_ms: int | None = Field(default=None, ge=1)
    age_ms: int | None = Field(default=None, ge=0)
    positions: dict[str, int]


class NumericCalibrationCommand(BaseModel):
    action: Literal[
        "snapshot",
        "capture_reference",
        "capture_endpoint",
        "capture_all_endpoints",
        "set_ranges",
        "save",
        "jog",
        "finish",
    ]
    entries: list[NumericCalibrationEntry] | None = Field(default=None, min_length=6, max_length=6)
    motor: Literal[
        "shoulder_pan",
        "shoulder_lift",
        "elbow_flex",
        "wrist_flex",
        "wrist_roll",
        "gripper",
    ] | None = None
    endpoint: Literal["a", "b"] | None = None
    delta: float | None = Field(default=None, ge=-5, le=5)
    confirm_motion: bool = False

    @model_validator(mode="after")
    def validate_action_payload(self) -> NumericCalibrationCommand:
        if self.action in {"set_ranges", "save"} and self.entries is None:
            raise ValueError("确认端点和保存校准必须提交 6 个舵机的完整数值")
        if self.action == "capture_endpoint" and (self.motor is None or self.endpoint is None):
            raise ValueError("记录单个端点必须指定舵机和端点 A/B")
        if self.action == "capture_all_endpoints" and self.endpoint is None:
            raise ValueError("记录全部端点必须指定端点 A/B")
        if self.action == "jog":
            if self.motor is None or self.delta is None or self.delta == 0:
                raise ValueError("点动必须指定舵机和 -5～5 的非零变化量")
            if not self.confirm_motion:
                raise ValueError("点动真实机械臂前必须再次确认")
        return self


class CameraConfigCreate(BaseModel):
    profile_id: str
    name: str = Field(min_length=1, max_length=120)
    backend: Literal["opencv", "realsense", "orbbec"] = "opencv"
    path: str = Field(min_length=1, max_length=240)
    device_id: str | None = Field(default=None, max_length=240)
    use_depth: bool = False
    width: int = Field(default=640, ge=160, le=7680)
    height: int = Field(default=480, ge=120, le=4320)
    fps: int = Field(default=30, ge=1, le=240)
    fourcc: str | None = Field(default="MJPG", min_length=4, max_length=4)
    rotation: Literal[0, 90, 180, 270] = 0

    @model_validator(mode="after")
    def validate_camera_target(self) -> CameraConfigCreate:
        if self.backend == "realsense":
            if not self.device_id or not _REALSENSE_ID.fullmatch(self.device_id):
                raise ValueError("RealSense 必须填写设备序列号或名称")
            if self.path != f"realsense:{self.device_id}":
                raise ValueError("RealSense 路径必须由设备序列号生成")
        else:
            if not _VIDEO_PATH.fullmatch(self.path):
                raise ValueError("OpenCV/Orbbec RGB 必须使用 Linux video 设备")
            if self.backend == "orbbec" and self.use_depth:
                raise ValueError("LeRobot v0.6 暂无 Orbbec 深度适配器，请先使用 RGB/UVC 模式")
        return self


class CameraConfigRead(CameraConfigCreate):
    id: str
    created_at: datetime
    updated_at: datetime


class CameraConfigListResponse(BaseModel):
    items: list[CameraConfigRead]


class CameraProbeRequest(BaseModel):
    backend: Literal["opencv", "realsense", "orbbec"] = "opencv"
    path: str = Field(min_length=1, max_length=240)
    device_id: str | None = Field(default=None, max_length=240)
    use_depth: bool = False
    width: int = Field(default=640, ge=160, le=7680)
    height: int = Field(default=480, ge=120, le=4320)
    fps: int = Field(default=30, ge=1, le=240)
    fourcc: str | None = Field(default="MJPG", min_length=4, max_length=4)
    rotation: Literal[0, 90, 180, 270] = 0

    @model_validator(mode="after")
    def validate_camera_target(self) -> CameraProbeRequest:
        if self.backend == "realsense":
            if (
                not self.device_id
                or not _REALSENSE_ID.fullmatch(self.device_id)
                or self.path != f"realsense:{self.device_id}"
            ):
                raise ValueError("RealSense 必须使用所选序列号生成的设备路径")
        else:
            if not _VIDEO_PATH.fullmatch(self.path):
                raise ValueError("OpenCV/Orbbec RGB 必须使用 Linux video 设备")
            if self.backend == "orbbec" and self.use_depth:
                raise ValueError("LeRobot v0.6 暂无 Orbbec 深度适配器，请先使用 RGB/UVC 模式")
        return self


class CameraProbeResponse(BaseModel):
    frame_received: bool
    depth_frame_received: bool = False
    backend: Literal["opencv", "realsense", "orbbec"]
    dependency_available: bool
    width: int
    height: int
    fps: float
    fourcc: str


class CameraBackendRead(BaseModel):
    id: Literal["opencv", "realsense", "orbbec"]
    title: str
    dependency_available: bool
    supports_rgb: bool
    supports_depth: bool
    recording_support: Literal["full", "rgb_only"]
    note: str


class CameraDiscoveredRead(BaseModel):
    backend: Literal["opencv", "realsense", "orbbec"]
    device_id: str
    path: str
    name: str
    firmware: str | None = None
    supports_depth: bool
    accessible: bool


class CameraDiscoveryResponse(BaseModel):
    backends: list[CameraBackendRead]
    devices: list[CameraDiscoveredRead]


class PlatformReportResponse(BaseModel):
    system: str
    architecture: str
    kernel: str
    distribution: str
    is_jetson: bool
    device_model: str | None = None
    tegra_release: str | None = None
    support_level: Literal["supported_x86_64", "documented_unverified", "unsupported"]
    blockers: list[str]
    warnings: list[str]
    guide: str


class UsbCameraEstimateRead(BaseModel):
    id: str | None = None
    name: str | None = None
    backend: str
    estimated_mbps: float


class UsbReportResponse(BaseModel):
    usbfs_memory_mb: int | None = None
    recommended_usbfs_memory_mb: int
    configured_cameras: list[UsbCameraEstimateRead]
    estimated_total_mbps: float
    estimate_note: str
    topology: str | None = None
    warnings: list[str]


class DiagnosticBundleRead(BaseModel):
    id: str
    created_at: datetime
    filename: str
    size_bytes: int
    redacted: bool
    download_url: str


class CalibrationFileRead(BaseModel):
    role: Literal["leader", "follower"]
    saved_at: datetime
    source_profile_id: str
    checksum_sha256: str
    recovered_from_equivalent_profile: bool


class HardwareCheckpointRead(BaseModel):
    operation: Literal["setup_motors", "calibrate", "teleoperate"]
    role: Literal["leader", "follower"] | None
    completed: bool
    latest_job: JobRead | None = None
    calibration_file: CalibrationFileRead | None = None


class HardwareProgressResponse(BaseModel):
    profile_id: str
    checkpoints: list[HardwareCheckpointRead]


class CaptureRecipeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    profile_id: str
    repo_id: str = Field(
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$",
        max_length=200,
    )
    task: str = Field(min_length=3, max_length=500)
    episode_count: int = Field(default=5, ge=1, le=1000)
    episode_duration_s: int = Field(default=30, ge=2, le=3600)
    reset_duration_s: int = Field(default=10, ge=0, le=600)
    fps: Literal[15, 20, 30, 60] = 30
    camera_ids: list[str] = Field(min_length=1, max_length=8)
    push_to_hub: bool = False
    hub_private: bool = True


class CaptureRecipeRead(CaptureRecipeCreate):
    id: str
    created_at: datetime
    updated_at: datetime


class CaptureRecipeListResponse(BaseModel):
    items: list[CaptureRecipeRead]


class CaptureEstimateResponse(BaseModel):
    estimated_bytes: int
    available_bytes: int
    enough_space: bool
    basis: str


class CaptureStart(BaseModel):
    recipe_id: str
    mode: Literal["new", "resume"] = "new"
    dataset_id: str | None = None
    confirm_safety: bool


class DatasetCameraRead(BaseModel):
    config_id: str
    feature_key: str
    depth_feature_key: str | None = None
    name: str
    backend: Literal["opencv", "realsense", "orbbec"] = "opencv"
    path: str
    device_id: str | None = None
    use_depth: bool = False
    width: int
    height: int
    fps: int


class DatasetRead(BaseModel):
    schema_version: int
    id: str
    repo_id: str
    root: str
    task: str
    profile_id: str
    recipe_id: str
    status: Literal[
        "preparing",
        "recording",
        "finalizing",
        "ready",
        "interrupted",
        "failed",
        "uploading",
        "uploaded",
    ]
    num_episodes: int
    num_frames: int
    size_bytes: int
    created_at: datetime
    updated_at: datetime
    last_job_id: str | None = None
    hub_url: str | None = None
    last_error: str | None = None
    camera_bindings: list[DatasetCameraRead] = Field(default_factory=list)
    last_session_planned_episodes: int = 0
    last_session_saved_episodes: int = 0
    source_dataset_id: str | None = None
    derivation: dict[str, Any] | None = None


class DatasetListResponse(BaseModel):
    items: list[DatasetRead]


class HuggingFaceStatusResponse(BaseModel):
    package_available: bool
    authenticated: bool
    token_source: Literal["environment_or_cache", "none"]
    note: str


class IntegrationStatusResponse(BaseModel):
    package_available: bool
    authenticated: bool
    token_source: Literal["environment_or_cache", "none"]
    note: str


class EpisodeVideoRead(BaseModel):
    key: str
    name: str
    from_timestamp: float
    to_timestamp: float


class EpisodeRead(BaseModel):
    episode_index: int
    length: int
    duration_s: float
    tasks: list[str]
    label: Literal["keep", "discard", "pending"]
    note: str
    video_streams: list[EpisodeVideoRead]


class EpisodeListResponse(BaseModel):
    dataset_id: str
    fps: int
    items: list[EpisodeRead]
    review_counts: dict[str, int]


class EpisodeReviewCreate(BaseModel):
    label: Literal["keep", "discard", "pending"]
    note: str = Field(default="", max_length=500)


class TimelineSampleRead(BaseModel):
    t: float
    state: list[float] | None = None
    action: list[float] | None = None


class EpisodeTimelineResponse(BaseModel):
    dataset_id: str
    episode_index: int
    fps: int
    total_frames: int
    sampled_frames: int
    state_names: list[str]
    action_names: list[str]
    samples: list[TimelineSampleRead]


class DatasetSchemaCheckRead(BaseModel):
    code: str
    title: str
    passed: bool
    summary: str


class DatasetSchemaResponse(BaseModel):
    dataset_id: str
    profile_id: str
    compatible: bool
    checks: list[DatasetSchemaCheckRead]


class DerivedDatasetCreate(BaseModel):
    repo_id: str = Field(
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$",
        max_length=200,
    )
    include_labels: list[Literal["keep", "pending"]] = Field(
        default_factory=lambda: ["keep"], min_length=1, max_length=2
    )
    confirm_exclusions: bool


class ReplayStart(BaseModel):
    dataset_id: str
    episode_index: int = Field(ge=0)
    profile_id: str
    confirm_safety: bool


class PolicyRead(BaseModel):
    type: Literal["act", "diffusion", "smolvla", "pi0", "pi05", "groot"]
    name: str
    family: str
    summary: str
    minimum_vram_gb: int
    supports_fresh_training: bool
    supports_peft: bool
    beginner_recommended: bool
    available: bool
    missing_dependencies: list[str]


class PolicyListResponse(BaseModel):
    items: list[PolicyRead]


class TrainingRecipeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    dataset_id: str
    policy_type: Literal["act", "diffusion", "smolvla", "pi0", "pi05", "groot"] = "act"
    steps: int = Field(default=100_000, ge=10, le=10_000_000)
    batch_size: int = Field(default=8, ge=1, le=1024)
    save_freq: int = Field(default=20_000, ge=10, le=10_000_000)
    log_freq: int = Field(default=200, ge=1, le=100_000)
    num_workers: int = Field(default=4, ge=0, le=64)
    device: Literal["cuda", "cpu"] = "cuda"
    use_amp: bool = False
    wandb_enabled: bool = False
    wandb_project: str = Field(default="armcanvas", min_length=1, max_length=120)
    push_to_hub: bool = False
    model_repo_id: str | None = Field(
        default=None,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$",
        max_length=200,
    )
    pretrained_model: str | None = Field(
        default=None,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$",
        max_length=300,
    )
    peft_enabled: bool = False
    peft_rank: int = Field(default=16, ge=1, le=256)


class TrainingRecipeRead(TrainingRecipeCreate):
    id: str
    created_at: datetime
    updated_at: datetime


class TrainingRecipeListResponse(BaseModel):
    items: list[TrainingRecipeRead]


class TrainingResourceResponse(BaseModel):
    policy_type: str
    device: str
    ready: bool
    checks: list[DatasetSchemaCheckRead]


class TrainingStart(BaseModel):
    recipe_id: str
    confirm_resources: bool


class ModelRead(BaseModel):
    schema_version: int
    id: str
    name: str
    training_recipe_id: str
    dataset_id: str
    dataset_repo_id: str
    profile_id: str
    policy_type: str
    status: Literal["preparing", "training", "ready", "interrupted", "failed", "uploaded"]
    output_dir: str
    resolved_config_path: str
    latest_checkpoint: str | None = None
    metrics: dict[str, Any]
    hub_url: str | None = None
    last_job_id: str | None = None
    last_error: str | None = None
    size_bytes: int
    created_at: datetime
    updated_at: datetime


class ModelListResponse(BaseModel):
    items: list[ModelRead]


class ModelResume(BaseModel):
    confirm_resources: bool


class InferenceStart(BaseModel):
    model_id: str
    profile_id: str
    repo_id: str = Field(
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*/inference_[A-Za-z0-9][A-Za-z0-9._-]*$",
        max_length=200,
    )
    task: str = Field(min_length=3, max_length=500)
    num_episodes: int = Field(default=5, ge=1, le=100)
    episode_duration_s: int = Field(default=30, ge=2, le=600)
    reset_duration_s: int = Field(default=10, ge=0, le=300)
    confirm_safety: bool


class InferenceResultCreate(BaseModel):
    success: bool
    note: str = Field(default="", max_length=500)


class InferenceEpisodeResultRead(BaseModel):
    episode_index: int
    success: bool
    note: str


class InferenceRead(BaseModel):
    schema_version: int
    id: str
    model_id: str
    profile_id: str
    dataset_id: str
    task: str
    num_episodes: int
    episode_duration_s: int
    reset_duration_s: int
    status: Literal[
        "preparing",
        "waiting_for_user",
        "running",
        "awaiting_review",
        "completed",
        "interrupted",
        "failed",
    ]
    results: list[InferenceEpisodeResultRead]
    success_rate: float | None = None
    last_job_id: str | None = None
    last_error: str | None = None
    created_at: datetime
    updated_at: datetime


class InferenceListResponse(BaseModel):
    items: list[InferenceRead]
