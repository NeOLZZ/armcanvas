import { AlertTriangle, Check, Database, FlaskConical, Play, Square, X } from "lucide-react";
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import {
  useDataset,
  useEvaluation,
  useJob,
  useJobEvents,
  useJobStream,
  useRecordEvaluationResult,
  useSendJobInput,
} from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";
import { StatusPill } from "../components/StatusPill";
import { terminalStates } from "../lib/format";

export function EvaluationSessionPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const jobId = params.get("job") ?? undefined;
  const job = useJob(jobId);
  const events = useJobEvents(jobId);
  const send = useSendJobInput();
  useJobStream(jobId);
  const evaluationId = job.data?.parameters.evaluation_id as string | undefined;
  const evaluation = useEvaluation(evaluationId);
  const dataset = useDataset(evaluation.data?.dataset_id);
  const record = useRecordEvaluationResult();
  const [notes, setNotes] = useState<Record<number, string>>({});
  const terminal = job.data ? terminalStates.has(job.data.state) : false;

  if (!jobId) return <ErrorPanel error={new Error("评估会话地址缺少任务 ID")} />;
  if (job.isPending) return <LoadingPanel message="正在恢复真机评估状态" />;
  if (job.error || !job.data) return <ErrorPanel error={job.error ?? new Error("评估任务不存在")} />;
  const completedEpisodes = dataset.data?.num_episodes ?? 0;
  return <div className="page-stack evaluation-session-page"><section className="page-hero compact-hero"><div><span className="eyebrow"><FlaskConical size={15} /> Phase 5 · 评估会话</span><h1>模型评估全程记录，结果由人确认</h1><p>刷新不会终止任务。异常运动时优先切断舵机电源。</p></div><StatusPill state={job.data.state} /></section>
    <section className="card evaluation-live"><span><FlaskConical size={24} /></span><div><small>{job.data.title}</small><h2>{job.data.message}</h2><p>计划 {String(job.data.parameters.episode_count)} 段 · 已写入 {completedEpisodes} 段</p></div><strong>{job.data.progress}%</strong><div className="progress-track"><span style={{ width: `${job.data.progress}%` }} /></div></section>
    {job.data.state === "waiting_for_user" && <section className="card final-motion-gate"><AlertTriangle size={30} /><div><span className="eyebrow">最终运动确认</span><h2>点击后才会加载模型并连接 Follower</h2><p>再次确认人员已离开活动范围、相机没有被遮挡、任务场景已经复位，物理断电触手可及。</p><button className="button button-danger" disabled={send.isPending} onClick={() => send.mutate({ jobId, action: "begin_evaluation" })}><Play size={16} /> 我已离开工作区，开始评估</button></div></section>}
    {!terminal && job.data.state !== "waiting_for_user" && <section className="card replay-stop-card"><div><Square size={18} /><span><strong>软件停止请求</strong><small>停止后会尽量 finalize 已完成的数据；异常运动请直接物理断电。</small></span></div><button className="button button-secondary" disabled={send.isPending} onClick={() => send.mutate({ jobId, action: "stop_evaluation" })}><Square size={14} /> 停止评估</button></section>}
    {evaluation.data && ["awaiting_review", "completed", "interrupted"].includes(evaluation.data.status) && completedEpisodes > 0 && <section className="card evaluation-review"><div className="card-heading"><div><span className="eyebrow">人工结论</span><h2>逐段标记任务是否成功</h2></div><strong>{evaluation.data.success_rate == null ? "待记录" : `${(evaluation.data.success_rate * 100).toFixed(0)}% 成功率`}</strong></div>{Array.from({ length: completedEpisodes }, (_, episodeIndex) => { const saved = evaluation.data?.results.find((item) => item.episode_index === episodeIndex); return <div className="evaluation-result-row" key={episodeIndex}><span><strong>Episode #{episodeIndex}</strong><small>{saved ? (saved.success ? "已标记成功" : "已标记失败") : "等待结论"}</small></span><input value={notes[episodeIndex] ?? saved?.note ?? ""} onChange={(event) => setNotes((current) => ({ ...current, [episodeIndex]: event.target.value }))} placeholder="原因或观察（可选）" /><button className="result-button failure" disabled={record.isPending} onClick={() => record.mutate({ evaluationId: evaluation.data!.id, episodeIndex, success: false, note: notes[episodeIndex] ?? saved?.note ?? "" })}><X size={14} /> 失败</button><button className="result-button success" disabled={record.isPending} onClick={() => record.mutate({ evaluationId: evaluation.data!.id, episodeIndex, success: true, note: notes[episodeIndex] ?? saved?.note ?? "" })}><Check size={14} /> 成功</button></div>; })}<button className="button button-secondary" onClick={() => navigate(`/datasets/${evaluation.data!.dataset_id}/review`)}><Database size={15} /> 打开视频与关节复盘</button></section>}
    <section className="card replay-event-list"><div className="card-heading"><div><span className="eyebrow">过程记录</span><h2>评估事件</h2></div></div>{events.data?.items.slice(-14).map((event) => <div className="replay-event" key={event.sequence}><span>{event.progress ?? job.data!.progress}%</span><p>{event.message}</p></div>)}</section>{(send.error || record.error) && <ErrorPanel error={send.error ?? record.error} />}{job.data.error_message && <ErrorPanel error={new Error(job.data.error_message)} />}</div>;
}
