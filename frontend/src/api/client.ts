import type { components } from "./schema";

type Schemas = components["schemas"];

export type ApiErrorPayload = Schemas["ErrorResponse"];
export type Check = Schemas["CheckRead"];
export type Dashboard = Schemas["DashboardResponse"];
export type Job = Schemas["JobRead"];
export type JobEvent = Schemas["JobEventRead"];
export type JobEventList = Schemas["JobEventListResponse"];
export type JobList = Schemas["JobListResponse"];
export type HardwareProfile = Schemas["HardwareProfileRead"];
export type HardwareProfileCreate = Schemas["HardwareProfileCreate"];
export type HardwarePreflight = Schemas["HardwarePreflightResponse"];
export type HardwareProgress = Schemas["HardwareProgressResponse"];
export type SerialDiscovery = Schemas["SerialDiscoveryResponse"];
export type CameraConfig = Schemas["CameraConfigRead"];
export type CameraConfigCreate = Schemas["CameraConfigCreate"];
export type CameraProbe = Schemas["CameraProbeResponse"];
export type CameraDiscovery = Schemas["CameraDiscoveryResponse"];
export type CaptureRecipe = Schemas["CaptureRecipeRead"];
export type CaptureRecipeCreate = Schemas["CaptureRecipeCreate"];
export type CaptureEstimate = Schemas["CaptureEstimateResponse"];
export type Dataset = Schemas["DatasetRead"];
export type Episode = Schemas["EpisodeRead"];
export type EpisodeList = Schemas["EpisodeListResponse"];
export type EpisodeTimeline = Schemas["EpisodeTimelineResponse"];
export type DatasetSchema = Schemas["DatasetSchemaResponse"];
export type Policy = Schemas["PolicyRead"];
export type TrainingRecipe = Schemas["TrainingRecipeRead"];
export type TrainingRecipeCreate = Schemas["TrainingRecipeCreate"];
export type TrainingResource = Schemas["TrainingResourceResponse"];
export type ModelArtifact = Schemas["ModelRead"];
export type Inference = Schemas["InferenceRead"];
export type IntegrationStatus = Schemas["IntegrationStatusResponse"];
export type HuggingFaceStatus = Schemas["HuggingFaceStatusResponse"];
export type SystemInfo = Schemas["SystemInfoResponse"];
export type SystemReport = Schemas["SystemReportResponse"];
export type Compatibility = Schemas["CompatibilityResponse"];
export type PlatformReport = Schemas["PlatformReportResponse"];
export type UsbReport = Schemas["UsbReportResponse"];
export type DiagnosticBundle = Schemas["DiagnosticBundleRead"];
export type NumericCalibrationEntry = {
  motor:
    | "shoulder_pan"
    | "shoulder_lift"
    | "elbow_flex"
    | "wrist_flex"
    | "wrist_roll"
    | "gripper";
  midpoint_raw: number;
  endpoint_a_raw: number;
  endpoint_b_raw: number;
  drive_mode: 0;
};
export type NumericCalibrationLive = Schemas["NumericCalibrationLiveRead"];
export type NumericCalibrationCommand =
  | { action: "snapshot" | "capture_reference" | "finish" }
  | {
      action: "capture_endpoint";
      motor: NumericCalibrationEntry["motor"];
      endpoint: "a" | "b";
    }
  | { action: "capture_all_endpoints"; endpoint: "a" | "b" }
  | { action: "set_ranges" | "save"; entries: NumericCalibrationEntry[] }
  | {
      action: "jog";
      motor: NumericCalibrationEntry["motor"];
      delta: number;
      confirm_motion: true;
    };

const configuredBase = import.meta.env.VITE_API_BASE_URL as string | undefined;
const browserOrigin = typeof window === "undefined" ? "http://127.0.0.1" : window.location.origin;
export const API_BASE_URL = new URL(
  configuredBase ?? "http://127.0.0.1:8000/api/v1",
  browserOrigin,
).toString().replace(/\/$/, "");

export class ApiError extends Error {
  readonly status: number;
  readonly problem?: ApiErrorPayload;

  constructor(status: number, message: string, problem?: ApiErrorPayload) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.problem = problem;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
  });
  if (!response.ok) {
    let problem: ApiErrorPayload | undefined;
    try {
      problem = (await response.json()) as ApiErrorPayload;
    } catch {
      problem = undefined;
    }
    throw new ApiError(response.status, problem?.message ?? "后端暂时无法完成这个请求", problem);
  }
  return (await response.json()) as T;
}

export const api = {
  health: () => request<Schemas["HealthResponse"]>("/health"),
  systemInfo: () => request<SystemInfo>("/system/info"),
  compatibility: () => request<Compatibility>("/compatibility"),
  runSystemChecks: () => request<SystemReport>("/system/checks", { method: "POST" }),
  dashboard: () => request<Dashboard>("/dashboard"),
  listJobs: () => request<JobList>("/jobs?limit=100"),
  getJob: (jobId: string) => request<Job>(`/jobs/${jobId}`),
  getJobEvents: (jobId: string, after = 0) =>
    request<JobEventList>(`/jobs/${jobId}/events?after=${after}`),
  getNumericCalibrationLive: (jobId: string) =>
    request<NumericCalibrationLive>(
      `/jobs/${jobId}/numeric-calibration/live`,
    ),
  cancelJob: (jobId: string) => request<Job>(`/jobs/${jobId}/cancel`, { method: "POST" }),
  sendJobInput: (
    jobId: string,
    action:
      | "continue"
      | "recalibrate"
      | "finish_episode"
      | "discard_episode"
      | "stop_session"
      | "begin_replay"
      | "stop_replay"
      | "begin_inference"
      | "stop_inference",
  ) =>
    request<Job>(`/jobs/${jobId}/input`, {
      method: "POST",
      body: JSON.stringify({ action }),
    }),
  discoverSerial: () => request<SerialDiscovery>("/hardware/serial"),
  listHardwareProfiles: () =>
    request<Schemas["HardwareProfileListResponse"]>("/hardware/profiles"),
  createHardwareProfile: (profile: HardwareProfileCreate) =>
    request<HardwareProfile>("/hardware/profiles", {
      method: "POST",
      body: JSON.stringify(profile),
    }),
  hardwarePreflight: (profileId: string) =>
    request<HardwarePreflight>(`/hardware/profiles/${profileId}/preflight`),
  hardwareProgress: (profileId: string) =>
    request<HardwareProgress>(`/hardware/profiles/${profileId}/progress`),
  startMotorSetup: (profileId: string, role: "leader" | "follower", confirmSafety: boolean) =>
    request<Job>("/hardware/jobs/setup-motors", {
      method: "POST",
      body: JSON.stringify({ profile_id: profileId, role, confirm_safety: confirmSafety }),
    }),
  startCalibration: (
    profileId: string,
    role: "leader" | "follower",
    confirmSafety: boolean,
    confirmMotorsInitialized = false,
  ) =>
    request<Job>("/hardware/jobs/calibrate", {
      method: "POST",
      body: JSON.stringify({
        profile_id: profileId,
        role,
        confirm_safety: confirmSafety,
        confirm_motors_initialized: confirmMotorsInitialized,
      }),
    }),
  startNumericCalibration: (
    profileId: string,
    role: "leader" | "follower",
    confirmSafety: boolean,
    confirmMotorsInitialized = false,
  ) =>
    request<Job>("/hardware/jobs/numeric-calibration", {
      method: "POST",
      body: JSON.stringify({
        profile_id: profileId,
        role,
        confirm_safety: confirmSafety,
        confirm_motors_initialized: confirmMotorsInitialized,
      }),
    }),
  sendNumericCalibrationCommand: (jobId: string, command: NumericCalibrationCommand) =>
    request<Job>(`/jobs/${jobId}/numeric-calibration`, {
      method: "POST",
      body: JSON.stringify(command),
    }),
  startTeleoperation: (profileId: string, confirmSafety: boolean) =>
    request<Job>("/hardware/jobs/teleoperate", {
      method: "POST",
      body: JSON.stringify({ profile_id: profileId, role: null, confirm_safety: confirmSafety }),
    }),
  listCameraConfigs: (profileId?: string) =>
    request<Schemas["CameraConfigListResponse"]>(
      `/hardware/cameras${profileId ? `?profile_id=${encodeURIComponent(profileId)}` : ""}`,
    ),
  createCameraConfig: (config: CameraConfigCreate) =>
    request<CameraConfig>("/hardware/cameras", {
      method: "POST",
      body: JSON.stringify(config),
    }),
  probeCamera: (config: Omit<CameraConfigCreate, "profile_id" | "name">) =>
    request<CameraProbe>("/hardware/cameras/probe", {
      method: "POST",
      body: JSON.stringify(config),
    }),
  discoverCameras: () => request<CameraDiscovery>("/hardware/cameras/discovery"),
  platformDiagnostics: () => request<PlatformReport>("/diagnostics/platform"),
  usbDiagnostics: () => request<UsbReport>("/diagnostics/usb"),
  createDiagnosticBundle: () =>
    request<DiagnosticBundle>("/diagnostics/bundles", { method: "POST" }),
  listCaptureRecipes: (profileId?: string) =>
    request<Schemas["CaptureRecipeListResponse"]>(
      `/capture/recipes${profileId ? `?profile_id=${encodeURIComponent(profileId)}` : ""}`,
    ),
  createCaptureRecipe: (recipe: CaptureRecipeCreate) =>
    request<CaptureRecipe>("/capture/recipes", {
      method: "POST",
      body: JSON.stringify(recipe),
    }),
  captureEstimate: (recipeId: string) =>
    request<CaptureEstimate>(`/capture/recipes/${recipeId}/estimate`),
  huggingFaceStatus: () => request<HuggingFaceStatus>("/capture/hugging-face/status"),
  listDatasets: () => request<Schemas["DatasetListResponse"]>("/datasets"),
  getDataset: (datasetId: string) => request<Dataset>(`/datasets/${datasetId}`),
  listEpisodes: (datasetId: string) =>
    request<EpisodeList>(`/datasets/${datasetId}/episodes`),
  reviewEpisode: (
    datasetId: string,
    episodeIndex: number,
    label: "keep" | "discard" | "pending",
    note: string,
  ) =>
    request<Episode>(`/datasets/${datasetId}/episodes/${episodeIndex}/review`, {
      method: "POST",
      body: JSON.stringify({ label, note }),
    }),
  episodeTimeline: (datasetId: string, episodeIndex: number) =>
    request<EpisodeTimeline>(`/datasets/${datasetId}/episodes/${episodeIndex}/timeline`),
  datasetSchema: (datasetId: string) =>
    request<DatasetSchema>(`/datasets/${datasetId}/schema`),
  deriveDataset: (
    datasetId: string,
    repoId: string,
    includeLabels: Array<"keep" | "pending">,
  ) =>
    request<Job>(`/datasets/${datasetId}/derive`, {
      method: "POST",
      body: JSON.stringify({
        repo_id: repoId,
        include_labels: includeLabels,
        confirm_exclusions: true,
      }),
    }),
  replayPreflight: (datasetId: string, profileId: string) =>
    request<DatasetSchema>(
      `/datasets/${datasetId}/replay-preflight?profile_id=${encodeURIComponent(profileId)}`,
    ),
  startReplay: (
    datasetId: string,
    episodeIndex: number,
    profileId: string,
    confirmSafety: boolean,
  ) =>
    request<Job>("/hardware/jobs/replay", {
      method: "POST",
      body: JSON.stringify({
        dataset_id: datasetId,
        episode_index: episodeIndex,
        profile_id: profileId,
        confirm_safety: confirmSafety,
      }),
    }),
  listPolicies: () => request<Schemas["PolicyListResponse"]>("/policies"),
  trainingResources: (policyType: string, device: "cuda" | "cpu") =>
    request<TrainingResource>(
      `/training/resources?policy_type=${encodeURIComponent(policyType)}&device=${device}`,
    ),
  trainingDatasetPreflight: (datasetId: string) =>
    request<DatasetSchema>(`/datasets/${datasetId}/training-preflight`),
  wandbStatus: () => request<IntegrationStatus>("/training/integrations/wandb"),
  listTrainingRecipes: (datasetId?: string) =>
    request<Schemas["TrainingRecipeListResponse"]>(
      `/training/recipes${datasetId ? `?dataset_id=${encodeURIComponent(datasetId)}` : ""}`,
    ),
  createTrainingRecipe: (recipe: TrainingRecipeCreate) =>
    request<TrainingRecipe>("/training/recipes", {
      method: "POST",
      body: JSON.stringify(recipe),
    }),
  startTraining: (recipeId: string) =>
    request<Job>("/training/jobs", {
      method: "POST",
      body: JSON.stringify({ recipe_id: recipeId, confirm_resources: true }),
    }),
  listModels: () => request<Schemas["ModelListResponse"]>("/models"),
  getModel: (modelId: string) => request<ModelArtifact>(`/models/${modelId}`),
  resumeTraining: (modelId: string) =>
    request<Job>(`/models/${modelId}/resume`, {
      method: "POST",
      body: JSON.stringify({ confirm_resources: true }),
    }),
  inferencePreflight: (modelId: string, profileId: string) =>
    request<DatasetSchema>(
      `/models/${modelId}/inference-preflight?profile_id=${encodeURIComponent(profileId)}`,
    ),
  listInferences: () => request<Schemas["InferenceListResponse"]>("/inferences"),
  getInference: (inferenceId: string) =>
    request<Inference>(`/inferences/${inferenceId}`),
  startInference: (input: {
    model_id: string;
    profile_id: string;
    repo_id: string;
    task: string;
    num_episodes: number;
    episode_duration_s: number;
    reset_duration_s: number;
  }) =>
    request<Job>("/inference/jobs", {
      method: "POST",
      body: JSON.stringify({ ...input, confirm_safety: true }),
    }),
  recordInferenceResult: (
    inferenceId: string,
    episodeIndex: number,
    success: boolean,
    note: string,
  ) =>
    request<Inference>(`/inferences/${inferenceId}/episodes/${episodeIndex}`, {
      method: "POST",
      body: JSON.stringify({ success, note }),
    }),
  startCapture: (
    recipeId: string,
    mode: "new" | "resume",
    datasetId: string | undefined,
    confirmSafety: boolean,
  ) =>
    request<Job>("/capture/jobs", {
      method: "POST",
      body: JSON.stringify({
        recipe_id: recipeId,
        mode,
        dataset_id: datasetId,
        confirm_safety: confirmSafety,
      }),
    }),
};

export function cameraPreviewUrl(cameraId: string): string {
  return `${API_BASE_URL}/hardware/cameras/${cameraId}/preview.mjpg`;
}

export function diagnosticBundleUrl(path: string): string {
  return new URL(path, new URL(API_BASE_URL).origin).toString();
}

export function episodeVideoUrl(datasetId: string, episodeIndex: number, key: string): string {
  return `${API_BASE_URL}/datasets/${datasetId}/episodes/${episodeIndex}/video?key=${encodeURIComponent(key)}`;
}

export function jobStreamUrl(jobId: string, after: number): string {
  const base = new URL(API_BASE_URL);
  base.protocol = base.protocol === "https:" ? "wss:" : "ws:";
  base.pathname = `${base.pathname}/jobs/${jobId}/stream`.replace(/\/+/g, "/");
  base.search = new URLSearchParams({ after: String(after) }).toString();
  return base.toString();
}
