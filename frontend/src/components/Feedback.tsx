import { AlertCircle, LoaderCircle, RefreshCw } from "lucide-react";

import { ApiError } from "../api/client";

export function LoadingPanel({ message = "正在读取状态…" }: { message?: string }) {
  return (
    <div className="feedback-panel loading-panel" role="status">
      <LoaderCircle className="spin" size={24} />
      <div><strong>{message}</strong><p>通常只需要几秒钟。</p></div>
    </div>
  );
}

export function ErrorPanel({ error, retry }: { error: Error; retry?: () => void }) {
  const apiError = error instanceof ApiError ? error : undefined;
  return (
    <div className="feedback-panel error-panel" role="alert">
      <AlertCircle size={24} />
      <div className="feedback-copy">
        <strong>{apiError?.problem?.message ?? "暂时无法读取信息"}</strong>
        <p>{apiError?.problem?.suggested_actions?.[0] ?? "请确认后端已启动，然后重新尝试。"}</p>
      </div>
      {retry && (
        <button className="button button-secondary" onClick={retry}>
          <RefreshCw size={16} /> 重试
        </button>
      )}
    </div>
  );
}
