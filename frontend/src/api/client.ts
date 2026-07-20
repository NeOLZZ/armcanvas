import type { components } from "./schema";

type Schemas = components["schemas"];

export type ApiErrorPayload = Schemas["ErrorResponse"];
export type Check = Schemas["CheckRead"];
export type Dashboard = Schemas["DashboardResponse"];
export type Job = Schemas["JobRead"];
export type JobEvent = Schemas["JobEventRead"];
export type JobEventList = Schemas["JobEventListResponse"];
export type JobList = Schemas["JobListResponse"];
export type SystemInfo = Schemas["SystemInfoResponse"];
export type SystemReport = Schemas["SystemReportResponse"];

const configuredBase = import.meta.env.VITE_API_BASE_URL as string | undefined;
export const API_BASE_URL = (configuredBase ?? "http://127.0.0.1:8000/api/v1").replace(/\/$/, "");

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
  runSystemChecks: () => request<SystemReport>("/system/checks", { method: "POST" }),
  dashboard: () => request<Dashboard>("/dashboard"),
  listJobs: () => request<JobList>("/jobs?limit=100"),
  getJob: (jobId: string) => request<Job>(`/jobs/${jobId}`),
  getJobEvents: (jobId: string, after = 0) =>
    request<JobEventList>(`/jobs/${jobId}/events?after=${after}`),
  createMockJob: (stepDelayMs = 450) =>
    request<Job>("/jobs/mock", {
      method: "POST",
      body: JSON.stringify({
        title: "体验完整 Mock 教学流程",
        step_delay_ms: stepDelayMs,
      }),
    }),
  cancelJob: (jobId: string) => request<Job>(`/jobs/${jobId}/cancel`, { method: "POST" }),
};

export function jobStreamUrl(jobId: string, after: number): string {
  const base = new URL(API_BASE_URL);
  base.protocol = base.protocol === "https:" ? "wss:" : "ws:";
  base.pathname = `${base.pathname}/jobs/${jobId}/stream`.replace(/\/+/g, "/");
  base.search = new URLSearchParams({ after: String(after) }).toString();
  return base.toString();
}
