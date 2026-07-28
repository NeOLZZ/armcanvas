import { AlertTriangle, Bot, Check, Database, Play, Square, X } from "lucide-react";
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import {
  useDataset,
  useInference,
  useJob,
  useJobEvents,
  useJobStream,
  useRecordInferenceResult,
  useSendJobInput,
} from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";
import { StatusPill } from "../components/StatusPill";
import { terminalStates } from "../lib/format";

export function InferenceSessionPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const jobId = params.get("job") ?? undefined;
  const job = useJob(jobId);
  const events = useJobEvents(jobId);
  const send = useSendJobInput();
  useJobStream(jobId);
  const inferenceId = job.data?.parameters.inference_id as string | undefined;
  const inference = useInference(inferenceId);
  const dataset = useDataset(inference.data?.dataset_id);
  const record = useRecordInferenceResult();
  const [notes, setNotes] = useState<Record<number, string>>({});
  const terminal = job.data ? terminalStates.has(job.data.state) : false;
  const actionError = send.error ?? record.error;

  if (!jobId) return <ErrorPanel error={new Error("推理会话地址缺少任务 ID")} />;
  if (job.isPending) return <LoadingPanel message="正在恢复模型推理状态" />;
  if (job.error || !job.data) {
    return <ErrorPanel error={job.error ?? new Error("推理任务不存在")} />;
  }

  const completedEpisodes = dataset.data?.num_episodes ?? 0;

  return (
    <div className="page-stack evaluation-session-page">
      <section className="page-hero compact-hero">
        <div>
          <span className="eyebrow"><Bot size={15} /> Phase 5 · 推理会话</span>
          <h1>模型正在根据视觉和关节状态控制机械臂</h1>
          <p>刷新页面不会终止任务。出现异常运动时，优先切断舵机电源。</p>
        </div>
        <StatusPill kind="job" value={job.data.state} />
      </section>

      <section className="card evaluation-live">
        <span><Bot size={24} /></span>
        <div>
          <small>{job.data.title}</small>
          <h2>{job.data.message}</h2>
          <p>
            计划执行 {String(job.data.parameters.episode_count)} 次 ·
            已保存 {completedEpisodes} 次
          </p>
        </div>
        <strong>{job.data.progress}%</strong>
        <div className="progress-track">
          <span style={{ width: `${job.data.progress}%` }} />
        </div>
      </section>

      {job.data.state === "waiting_for_user" && (
        <section className="card final-motion-gate">
          <AlertTriangle size={30} />
          <div>
            <span className="eyebrow">最终运动确认</span>
            <h2>点击后才会加载模型并连接 Follower</h2>
            <p>
              再次确认人员已离开活动范围、相机没有被遮挡、任务场景已经准备好，
              并且物理断电触手可及。
            </p>
            <button
              className="button button-danger"
              disabled={send.isPending}
              onClick={() => send.mutate({ jobId, action: "begin_inference" })}
            >
              <Play size={16} /> 我已离开工作区，开始模型推理
            </button>
          </div>
        </section>
      )}

      {!terminal && job.data.state !== "waiting_for_user" && (
        <section className="card replay-stop-card">
          <div>
            <Square size={18} />
            <span>
              <strong>软件停止请求</strong>
              <small>停止后会尽量保存已完成的记录；异常运动请直接物理断电。</small>
            </span>
          </div>
          <button
            className="button button-secondary"
            disabled={send.isPending}
            onClick={() => send.mutate({ jobId, action: "stop_inference" })}
          >
            <Square size={14} /> 停止推理
          </button>
        </section>
      )}

      {inference.data &&
        ["awaiting_review", "completed", "interrupted"].includes(inference.data.status) &&
        completedEpisodes > 0 && (
          <section className="card evaluation-review">
            <div className="card-heading">
              <div>
                <span className="eyebrow">可选记录</span>
                <h2>给每次执行补充结果和观察</h2>
              </div>
              <strong>
                已记录 {inference.data.results.length} / {completedEpisodes}
              </strong>
            </div>
            {Array.from({ length: completedEpisodes }, (_, episodeIndex) => {
              const saved = inference.data?.results.find(
                (item) => item.episode_index === episodeIndex,
              );
              return (
                <div className="evaluation-result-row" key={episodeIndex}>
                  <span>
                    <strong>第 {episodeIndex + 1} 次执行</strong>
                    <small>
                      {saved ? (saved.success ? "任务已完成" : "任务未完成") : "尚未补充记录"}
                    </small>
                  </span>
                  <input
                    value={notes[episodeIndex] ?? saved?.note ?? ""}
                    onChange={(event) =>
                      setNotes((current) => ({
                        ...current,
                        [episodeIndex]: event.target.value,
                      }))
                    }
                    placeholder="观察或异常说明（可选）"
                  />
                  <button
                    className="result-button failure"
                    disabled={record.isPending}
                    onClick={() =>
                      record.mutate({
                        inferenceId: inference.data!.id,
                        episodeIndex,
                        success: false,
                        note: notes[episodeIndex] ?? saved?.note ?? "",
                      })
                    }
                  >
                    <X size={14} /> 未完成
                  </button>
                  <button
                    className="result-button success"
                    disabled={record.isPending}
                    onClick={() =>
                      record.mutate({
                        inferenceId: inference.data!.id,
                        episodeIndex,
                        success: true,
                        note: notes[episodeIndex] ?? saved?.note ?? "",
                      })
                    }
                  >
                    <Check size={14} /> 已完成
                  </button>
                </div>
              );
            })}
            <button
              className="button button-secondary"
              onClick={() => navigate(`/datasets/${inference.data!.dataset_id}/review`)}
            >
              <Database size={15} /> 打开视频与关节复盘
            </button>
          </section>
        )}

      <section className="card replay-event-list">
        <div className="card-heading">
          <div><span className="eyebrow">过程记录</span><h2>推理事件</h2></div>
        </div>
        {events.data?.items.slice(-14).map((event) => (
          <div className="replay-event" key={event.sequence}>
            <span>{event.progress ?? job.data!.progress}%</span>
            <p>{event.message}</p>
          </div>
        ))}
      </section>

      {actionError && <ErrorPanel error={actionError} />}
      {job.data.error_message && <ErrorPanel error={new Error(job.data.error_message)} />}
    </div>
  );
}
