import { useEffect, useRef } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, jobStreamUrl, type Job, type JobEventList } from "./client";

export const queryKeys = {
  health: ["health"] as const,
  dashboard: ["dashboard"] as const,
  systemInfo: ["system-info"] as const,
  systemChecks: ["system-checks"] as const,
  jobs: ["jobs"] as const,
  job: (jobId: string) => ["job", jobId] as const,
  events: (jobId: string) => ["job-events", jobId] as const,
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

export function useCreateMockJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api.createMockJob(),
    onSuccess: (job) => {
      queryClient.setQueryData(queryKeys.job(job.id), job);
      void queryClient.invalidateQueries({ queryKey: queryKeys.jobs });
      void queryClient.invalidateQueries({ queryKey: queryKeys.dashboard });
    },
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
