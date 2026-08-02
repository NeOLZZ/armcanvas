import { useEffect, useRef } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  api,
  jobStreamUrl,
  type CameraConfigCreate,
  type CaptureRecipeCreate,
  type HardwareProfileCreate,
  type Job,
  type JobEventList,
  type NumericCalibrationCommand,
  type TrainingRecipeCreate,
} from "./client";

export const queryKeys = {
  health: ["health"] as const,
  dashboard: ["dashboard"] as const,
  systemInfo: ["system-info"] as const,
  systemChecks: ["system-checks"] as const,
  compatibility: ["compatibility"] as const,
  jobs: ["jobs"] as const,
  job: (jobId: string) => ["job", jobId] as const,
  events: (jobId: string) => ["job-events", jobId] as const,
  numericCalibrationLive: (jobId: string) =>
    ["numeric-calibration-live", jobId] as const,
  serial: ["hardware-serial"] as const,
  profiles: ["hardware-profiles"] as const,
  preflight: (profileId: string) => ["hardware-preflight", profileId] as const,
  progress: (profileId: string) => ["hardware-progress", profileId] as const,
  cameras: (profileId: string) => ["hardware-cameras", profileId] as const,
  cameraDiscovery: ["camera-discovery"] as const,
  platformDiagnostics: ["platform-diagnostics"] as const,
  usbDiagnostics: ["usb-diagnostics"] as const,
  recipes: (profileId: string) => ["capture-recipes", profileId] as const,
  estimate: (recipeId: string) => ["capture-estimate", recipeId] as const,
  datasets: ["datasets"] as const,
  dataset: (datasetId: string) => ["dataset", datasetId] as const,
  episodes: (datasetId: string) => ["dataset-episodes", datasetId] as const,
  timeline: (datasetId: string, episodeIndex: number) =>
    ["dataset-timeline", datasetId, episodeIndex] as const,
  schema: (datasetId: string) => ["dataset-schema", datasetId] as const,
  replayPreflight: (datasetId: string, profileId: string) =>
    ["replay-preflight", datasetId, profileId] as const,
  huggingFace: ["hugging-face-status"] as const,
  wandb: ["wandb-status"] as const,
  policies: ["policies"] as const,
  trainingResources: (policyType: string, device: string) =>
    ["training-resources", policyType, device] as const,
  trainingDataset: (datasetId: string) => ["training-dataset", datasetId] as const,
  trainingRecipes: (datasetId: string) => ["training-recipes", datasetId] as const,
  models: ["models"] as const,
  model: (modelId: string) => ["model", modelId] as const,
  inferencePreflight: (modelId: string, profileId: string) =>
    ["inference-preflight", modelId, profileId] as const,
  inferences: ["inferences"] as const,
  inference: (inferenceId: string) => ["inference", inferenceId] as const,
};

export function useBackendHealth() {
  return useQuery({
    queryKey: queryKeys.health,
    queryFn: api.health,
    retry: 1,
    refetchInterval: 10_000,
  });
}

export function useDashboard() {
  return useQuery({ queryKey: queryKeys.dashboard, queryFn: api.dashboard, refetchInterval: 2_000 });
}

export function useSystemInfo() {
  return useQuery({ queryKey: queryKeys.systemInfo, queryFn: api.systemInfo, staleTime: 60_000 });
}

export function useSystemChecks() {
  return useQuery({
    queryKey: queryKeys.systemChecks,
    queryFn: api.runSystemChecks,
    staleTime: 30_000,
    retry: false,
  });
}

export function useCompatibility() {
  return useQuery({ queryKey: queryKeys.compatibility, queryFn: api.compatibility, staleTime: 60_000 });
}

export function useJobs() {
  return useQuery({ queryKey: queryKeys.jobs, queryFn: api.listJobs, refetchInterval: 1_000 });
}

export function useJob(jobId?: string) {
  return useQuery({
    queryKey: queryKeys.job(jobId ?? ""),
    queryFn: () => api.getJob(jobId!),
    enabled: Boolean(jobId),
    refetchInterval: (query) => {
      const state = query.state.data?.state;
      return state && ["succeeded", "failed", "cancelled", "interrupted"].includes(state)
        ? false
        : 1_000;
    },
  });
}

export function useJobEvents(jobId?: string) {
  return useQuery({
    queryKey: queryKeys.events(jobId ?? ""),
    queryFn: () => api.getJobEvents(jobId!),
    enabled: Boolean(jobId),
    refetchInterval: 1_500,
  });
}

export function useNumericCalibrationLive(
  jobId?: string,
  enabled = true,
) {
  return useQuery({
    queryKey: queryKeys.numericCalibrationLive(jobId ?? ""),
    queryFn: () => api.getNumericCalibrationLive(jobId!),
    enabled: Boolean(jobId) && enabled,
    refetchInterval: (query) => (query.state.error ? 1_000 : 100),
    retry: false,
  });
}

export function useCancelJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (jobId: string) => api.cancelJob(jobId),
    onSuccess: (job) => {
      queryClient.setQueryData(queryKeys.job(job.id), job);
      void queryClient.invalidateQueries({ queryKey: queryKeys.events(job.id) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.jobs });
    },
  });
}

export function useSendJobInput() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      jobId,
      action,
    }: {
      jobId: string;
      action:
        | "continue"
        | "recalibrate"
        | "begin_episode"
        | "finish_episode"
        | "discard_episode"
        | "stop_session"
        | "begin_replay"
        | "stop_replay"
        | "begin_inference"
        | "stop_inference";
    }) =>
      api.sendJobInput(jobId, action),
    onSuccess: (job) => {
      queryClient.setQueryData(queryKeys.job(job.id), job);
      void queryClient.invalidateQueries({ queryKey: queryKeys.events(job.id) });
    },
  });
}

export function useSerialDiscovery() {
  return useQuery({
    queryKey: queryKeys.serial,
    queryFn: api.discoverSerial,
    refetchInterval: 3_000,
  });
}

export function useHardwareProfiles() {
  return useQuery({ queryKey: queryKeys.profiles, queryFn: api.listHardwareProfiles });
}

export function useCreateHardwareProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (profile: HardwareProfileCreate) => api.createHardwareProfile(profile),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.profiles });
      void queryClient.invalidateQueries({ queryKey: queryKeys.dashboard });
    },
  });
}

export function useRenameHardwareProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ profileId, name }: { profileId: string; name: string }) =>
      api.renameHardwareProfile(profileId, name),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.profiles });
      void queryClient.invalidateQueries({ queryKey: queryKeys.dashboard });
    },
  });
}

export function useHardwarePreflight(profileId?: string) {
  return useQuery({
    queryKey: queryKeys.preflight(profileId ?? ""),
    queryFn: () => api.hardwarePreflight(profileId!),
    enabled: Boolean(profileId),
    refetchInterval: 3_000,
  });
}

export function useHardwareProgress(profileId?: string) {
  return useQuery({
    queryKey: queryKeys.progress(profileId ?? ""),
    queryFn: () => api.hardwareProgress(profileId!),
    enabled: Boolean(profileId),
    refetchInterval: 2_000,
  });
}

export function useStartHardwareJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: {
      operation: "setup" | "teleoperate";
      profileId: string;
      role?: "leader" | "follower";
    }) => {
      if (input.operation === "setup") {
        return api.startMotorSetup(input.profileId, input.role!, true);
      }
      return api.startTeleoperation(input.profileId, true);
    },
    onSuccess: (job) => {
      queryClient.setQueryData(queryKeys.job(job.id), job);
      void queryClient.invalidateQueries({ queryKey: queryKeys.jobs });
    },
  });
}

export function useStartNumericCalibration() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: {
      profileId: string;
      role: "leader" | "follower";
      confirmMotorsInitialized?: boolean;
    }) =>
      api.startNumericCalibration(
        input.profileId,
        input.role,
        true,
        input.confirmMotorsInitialized,
      ),
    onSuccess: (job) => {
      queryClient.setQueryData(queryKeys.job(job.id), job);
      void queryClient.invalidateQueries({ queryKey: queryKeys.jobs });
    },
  });
}

export function useNumericCalibrationCommand() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      jobId,
      command,
    }: {
      jobId: string;
      command: NumericCalibrationCommand;
    }) => api.sendNumericCalibrationCommand(jobId, command),
    onSuccess: (job) => {
      queryClient.setQueryData(queryKeys.job(job.id), job);
      void queryClient.invalidateQueries({ queryKey: queryKeys.events(job.id) });
    },
  });
}

export function useCameraConfigs(profileId?: string) {
  return useQuery({
    queryKey: queryKeys.cameras(profileId ?? ""),
    queryFn: () => api.listCameraConfigs(profileId),
    enabled: Boolean(profileId),
  });
}

export function useCreateCameraConfig() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (config: CameraConfigCreate) => api.createCameraConfig(config),
    onSuccess: (config) =>
      void queryClient.invalidateQueries({ queryKey: queryKeys.cameras(config.profile_id) }),
  });
}

export function useProbeCamera() {
  return useMutation({ mutationFn: api.probeCamera });
}

export function useCameraDiscovery() {
  return useQuery({
    queryKey: queryKeys.cameraDiscovery,
    queryFn: api.discoverCameras,
    staleTime: 15_000,
  });
}

export function usePlatformDiagnostics() {
  return useQuery({
    queryKey: queryKeys.platformDiagnostics,
    queryFn: api.platformDiagnostics,
    staleTime: 30_000,
  });
}

export function useUsbDiagnostics() {
  return useQuery({
    queryKey: queryKeys.usbDiagnostics,
    queryFn: api.usbDiagnostics,
    staleTime: 15_000,
  });
}

export function useCreateDiagnosticBundle() {
  return useMutation({ mutationFn: api.createDiagnosticBundle });
}

export function useCaptureRecipes(profileId?: string) {
  return useQuery({
    queryKey: queryKeys.recipes(profileId ?? ""),
    queryFn: () => api.listCaptureRecipes(profileId),
    enabled: Boolean(profileId),
  });
}

export function useCreateCaptureRecipe() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (recipe: CaptureRecipeCreate) => api.createCaptureRecipe(recipe),
    onSuccess: (recipe) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.recipes(recipe.profile_id) });
    },
  });
}

export function useCaptureEstimate(recipeId?: string) {
  return useQuery({
    queryKey: queryKeys.estimate(recipeId ?? ""),
    queryFn: () => api.captureEstimate(recipeId!),
    enabled: Boolean(recipeId),
  });
}

export function useHuggingFaceStatus() {
  return useQuery({ queryKey: queryKeys.huggingFace, queryFn: api.huggingFaceStatus });
}

export function useDatasets() {
  return useQuery({ queryKey: queryKeys.datasets, queryFn: api.listDatasets, refetchInterval: 3_000 });
}

export function useDataset(datasetId?: string) {
  return useQuery({
    queryKey: queryKeys.dataset(datasetId ?? ""),
    queryFn: () => api.getDataset(datasetId!),
    enabled: Boolean(datasetId),
    refetchInterval: 2_000,
  });
}

export function useDatasetEpisodes(datasetId?: string) {
  return useQuery({
    queryKey: queryKeys.episodes(datasetId ?? ""),
    queryFn: () => api.listEpisodes(datasetId!),
    enabled: Boolean(datasetId),
  });
}

export function useReviewEpisode() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: {
      datasetId: string;
      episodeIndex: number;
      label: "keep" | "discard" | "pending";
      note: string;
    }) => api.reviewEpisode(input.datasetId, input.episodeIndex, input.label, input.note),
    onSuccess: (episode, input) => {
      queryClient.setQueryData(queryKeys.episodes(input.datasetId), (current: Awaited<ReturnType<typeof api.listEpisodes>> | undefined) => {
        if (!current) return current;
        const items = current.items.map((item) =>
          item.episode_index === episode.episode_index ? episode : item,
        );
        const review_counts = { keep: 0, discard: 0, pending: 0 };
        for (const item of items) review_counts[item.label] += 1;
        return { ...current, items, review_counts };
      });
    },
  });
}

export function useEpisodeTimeline(datasetId?: string, episodeIndex?: number) {
  return useQuery({
    queryKey: queryKeys.timeline(datasetId ?? "", episodeIndex ?? -1),
    queryFn: () => api.episodeTimeline(datasetId!, episodeIndex!),
    enabled: Boolean(datasetId) && episodeIndex !== undefined,
    staleTime: 5 * 60_000,
  });
}

export function useDatasetSchema(datasetId?: string) {
  return useQuery({
    queryKey: queryKeys.schema(datasetId ?? ""),
    queryFn: () => api.datasetSchema(datasetId!),
    enabled: Boolean(datasetId),
    staleTime: 60_000,
  });
}

export function useDeriveDataset() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: {
      datasetId: string;
      repoId: string;
      includeLabels: Array<"keep" | "pending">;
    }) => api.deriveDataset(input.datasetId, input.repoId, input.includeLabels),
    onSuccess: (job) => {
      queryClient.setQueryData(queryKeys.job(job.id), job);
      void queryClient.invalidateQueries({ queryKey: queryKeys.datasets });
      void queryClient.invalidateQueries({ queryKey: queryKeys.jobs });
    },
  });
}

export function useReplayPreflight(datasetId?: string, profileId?: string) {
  return useQuery({
    queryKey: queryKeys.replayPreflight(datasetId ?? "", profileId ?? ""),
    queryFn: () => api.replayPreflight(datasetId!, profileId!),
    enabled: Boolean(datasetId && profileId),
    refetchInterval: 3_000,
  });
}

export function useStartReplay() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: {
      datasetId: string;
      episodeIndex: number;
      profileId: string;
    }) => api.startReplay(input.datasetId, input.episodeIndex, input.profileId, true),
    onSuccess: (job) => {
      queryClient.setQueryData(queryKeys.job(job.id), job);
      void queryClient.invalidateQueries({ queryKey: queryKeys.jobs });
    },
  });
}

export function useStartCapture() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      recipeId,
      mode,
      datasetId,
    }: {
      recipeId: string;
      mode: "new" | "resume";
      datasetId?: string;
    }) => api.startCapture(recipeId, mode, datasetId, true),
    onSuccess: (job) => {
      queryClient.setQueryData(queryKeys.job(job.id), job);
      void queryClient.invalidateQueries({ queryKey: queryKeys.jobs });
      void queryClient.invalidateQueries({ queryKey: queryKeys.datasets });
    },
  });
}

export function usePolicies() {
  return useQuery({ queryKey: queryKeys.policies, queryFn: api.listPolicies, staleTime: 60_000 });
}

export function useTrainingResources(policyType?: string, device: "cuda" | "cpu" = "cuda") {
  return useQuery({
    queryKey: queryKeys.trainingResources(policyType ?? "", device),
    queryFn: () => api.trainingResources(policyType!, device),
    enabled: Boolean(policyType),
    refetchInterval: 5_000,
  });
}

export function useTrainingDatasetPreflight(datasetId?: string) {
  return useQuery({
    queryKey: queryKeys.trainingDataset(datasetId ?? ""),
    queryFn: () => api.trainingDatasetPreflight(datasetId!),
    enabled: Boolean(datasetId),
    staleTime: 30_000,
  });
}

export function useWandbStatus() {
  return useQuery({ queryKey: queryKeys.wandb, queryFn: api.wandbStatus, staleTime: 30_000 });
}

export function useTrainingRecipes(datasetId?: string) {
  return useQuery({
    queryKey: queryKeys.trainingRecipes(datasetId ?? ""),
    queryFn: () => api.listTrainingRecipes(datasetId),
    enabled: Boolean(datasetId),
  });
}

export function useCreateTrainingRecipe() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (recipe: TrainingRecipeCreate) => api.createTrainingRecipe(recipe),
    onSuccess: (recipe) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.trainingRecipes(recipe.dataset_id) });
    },
  });
}

export function useStartTraining() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (recipeId: string) => api.startTraining(recipeId),
    onSuccess: (job) => {
      queryClient.setQueryData(queryKeys.job(job.id), job);
      void queryClient.invalidateQueries({ queryKey: queryKeys.jobs });
      void queryClient.invalidateQueries({ queryKey: queryKeys.models });
    },
  });
}

export function useModels() {
  return useQuery({ queryKey: queryKeys.models, queryFn: api.listModels, refetchInterval: 3_000 });
}

export function useModel(modelId?: string) {
  return useQuery({
    queryKey: queryKeys.model(modelId ?? ""),
    queryFn: () => api.getModel(modelId!),
    enabled: Boolean(modelId),
    refetchInterval: 2_000,
  });
}

export function useResumeTraining() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (modelId: string) => api.resumeTraining(modelId),
    onSuccess: (job) => {
      queryClient.setQueryData(queryKeys.job(job.id), job);
      void queryClient.invalidateQueries({ queryKey: queryKeys.models });
    },
  });
}

export function useInferencePreflight(modelId?: string, profileId?: string) {
  return useQuery({
    queryKey: queryKeys.inferencePreflight(modelId ?? "", profileId ?? ""),
    queryFn: () => api.inferencePreflight(modelId!, profileId!),
    enabled: Boolean(modelId && profileId),
    refetchInterval: 3_000,
  });
}

export function useInferences() {
  return useQuery({
    queryKey: queryKeys.inferences,
    queryFn: api.listInferences,
    refetchInterval: 3_000,
  });
}

export function useInference(inferenceId?: string) {
  return useQuery({
    queryKey: queryKeys.inference(inferenceId ?? ""),
    queryFn: () => api.getInference(inferenceId!),
    enabled: Boolean(inferenceId),
    refetchInterval: 2_000,
  });
}

export function useStartInference() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.startInference,
    onSuccess: (job) => {
      queryClient.setQueryData(queryKeys.job(job.id), job);
      void queryClient.invalidateQueries({ queryKey: queryKeys.inferences });
      void queryClient.invalidateQueries({ queryKey: queryKeys.datasets });
    },
  });
}

export function useRecordInferenceResult() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: {
      inferenceId: string;
      episodeIndex: number;
      success: boolean;
      note: string;
    }) => api.recordInferenceResult(input.inferenceId, input.episodeIndex, input.success, input.note),
    onSuccess: (inference) => {
      queryClient.setQueryData(queryKeys.inference(inference.id), inference);
      void queryClient.invalidateQueries({ queryKey: queryKeys.inferences });
    },
  });
}

type StreamMessage =
  | { type: "events"; events: JobEventList["items"]; next_after: number }
  | { type: "snapshot"; job: Job }
  | { type: "error"; code: string; message: string };

export function useJobStream(jobId?: string) {
  const queryClient = useQueryClient();
  const sequenceRef = useRef(0);

  useEffect(() => {
    if (!jobId) return;
    let disposed = false;
    let socket: WebSocket | undefined;
    let reconnectTimer: number | undefined;
    let terminal = false;

    const connect = () => {
      if (disposed || terminal) return;
      const cached = queryClient.getQueryData<JobEventList>(queryKeys.events(jobId));
      sequenceRef.current = Math.max(sequenceRef.current, cached?.next_after ?? 0);
      socket = new WebSocket(jobStreamUrl(jobId, sequenceRef.current));
      socket.onmessage = (event) => {
        const message = JSON.parse(event.data as string) as StreamMessage;
        if (message.type === "events") {
          sequenceRef.current = Math.max(sequenceRef.current, message.next_after);
          queryClient.setQueryData<JobEventList>(queryKeys.events(jobId), (current) => {
            const combined = [...(current?.items ?? []), ...message.events];
            const unique = [...new Map(combined.map((item) => [item.sequence, item])).values()];
            unique.sort((left, right) => left.sequence - right.sequence);
            return { items: unique, next_after: sequenceRef.current };
          });
        }
        if (message.type === "snapshot") {
          queryClient.setQueryData(queryKeys.job(jobId), message.job);
          terminal = ["succeeded", "failed", "cancelled", "interrupted"].includes(
            message.job.state,
          );
          void queryClient.invalidateQueries({ queryKey: queryKeys.jobs });
          void queryClient.invalidateQueries({ queryKey: queryKeys.dashboard });
        }
      };
      socket.onclose = () => {
        if (!disposed && !terminal) reconnectTimer = window.setTimeout(connect, 700);
      };
    };

    connect();
    return () => {
      disposed = true;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      socket?.close();
    };
  }, [jobId, queryClient]);
}
