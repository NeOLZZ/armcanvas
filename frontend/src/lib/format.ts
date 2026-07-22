import type { Check, Job } from "../api/client";

export const terminalStates = new Set<Job["state"]>([
  "succeeded",
  "failed",
  "cancelled",
  "interrupted",
]);

export const stateLabels: Record<Job["state"], string> = {
  queued: "等待中",
  preparing: "准备中",
  waiting_for_user: "等待确认",
  running: "运行中",
  finalizing: "正在收尾",
  succeeded: "已完成",
  failed: "失败",
  cancelled: "已停止",
  interrupted: "已中断",
};

export const checkLabels: Record<Check["status"], string> = {
  pass: "通过",
  warning: "需处理",
  fail: "未通过",
  info: "提示",
};

export function formatTime(value?: string | null): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("zh-CN", {
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).format(new Date(value));
}

export function formatBytes(value?: number | null): string {
  if (value === undefined || value === null) return "—";
  if (value < 1024) return `${value} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let size = value / 1024;
  let index = 0;
  while (size >= 1024 && index < units.length - 1) {
    size /= 1024;
    index += 1;
  }
  return `${size.toFixed(size >= 10 ? 1 : 2)} ${units[index]}`;
}

export function countChecks(checks: Check[]) {
  return checks.reduce(
    (counts, check) => {
      counts[check.status] += 1;
      return counts;
    },
    { pass: 0, warning: 0, fail: 0, info: 0 },
  );
}
