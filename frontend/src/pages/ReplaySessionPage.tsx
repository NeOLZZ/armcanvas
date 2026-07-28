import { AlertTriangle, ArrowLeft, Check, Hand, Play, ShieldCheck, Square } from "lucide-react";
import { useMemo } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { useJob, useJobEvents, useJobStream, useSendJobInput } from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";
import { StatusPill } from "../components/StatusPill";
import { terminalStates } from "../lib/format";

export function ReplaySessionPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const jobId = params.get("job") ?? undefined;
  const job = useJob(jobId);
  const events = useJobEvents(jobId);
  const send = useSendJobInput();
  useJobStream(jobId);
  const ready = useMemo(() => [...(events.data?.items ?? [])].reverse().find((event) => event.kind === "replay_state" && event.payload.event === "ready"), [events.data]);
  const deltas = (ready?.payload.deltas ?? {}) as Record<string, number>;
  const terminal = job.data ? terminalStates.has(job.data.state) : false;

  if (!jobId) return <ErrorPanel error={new Error("回放会话地址缺少任务 ID")} />;
  if (job.isPending) return <LoadingPanel message="正在恢复回放任务状态" />;
  if (job.error || !job.data) return <ErrorPanel error={job.error ?? new Error("没有找到回放任务")} retry={() => void job.refetch()} />;

  return <div className="page-stack replay-session-page">
    <section className="page-hero compact-hero"><div><span className="eyebrow"><ShieldCheck size={15} /> Phase 4 · 安全回放</span><h1>先核对姿态，再由你亲自开始</h1><p>后端任务不依赖当前页面；刷新后仍会重新订阅。发生异常请优先物理断电。</p></div><StatusPill kind="job" value={job.data.state} /></section>
    <section className={`card replay-live-card state-${job.data.state}`}><span>{job.data.state === "waiting_for_user" ? <Hand size={25} /> : terminal ? <Check size={25} /> : <Play size={25} />}</span><div><small>{job.data.title}</small><h2>{job.data.message}</h2><p>进度 {job.data.progress}% · episode #{String(job.data.parameters.episode_index)}</p></div><strong>{job.data.progress}%</strong><div className="progress-track"><span style={{ width: `${job.data.progress}%` }} /></div></section>

    {job.data.state === "waiting_for_user" && <section className="card pose-confirm-card"><div><span className="eyebrow">最后一道运动门</span><h2>起始姿态差值在限制内</h2><p>确认 Follower 周围无人、无障碍物，手已离开机械臂。点击后将按数据集帧率开始发送动作。</p></div><div className="pose-delta-grid">{Object.entries(deltas).map(([name, value]) => <span key={name}><small>{name}</small><strong>{value.toFixed(2)}°</strong></span>)}</div><div className="danger-callout"><AlertTriangle size={18} /><p>回放可能突然运动。浏览器停止按钮依赖网络和软件，不能替代切断舵机电源。</p></div><button className="button button-danger replay-begin" disabled={send.isPending} onClick={() => send.mutate({ jobId, action: "begin_replay" })}><Play size={16} /> 我已离开工作区，开始回放</button></section>}

    {!terminal && <section className="card replay-stop-card"><div><Square size={18} /><span><strong>需要停止软件任务？</strong><small>先点击停止；若机械臂行为异常，直接切断舵机电源。</small></span></div><button className="button button-secondary" disabled={send.isPending} onClick={() => send.mutate({ jobId, action: "stop_replay" })}><Square size={14} /> 请求停止回放</button></section>}
    {send.error && <ErrorPanel error={send.error} />}
    {job.data.error_message && <ErrorPanel error={new Error(job.data.error_message)} />}

    <section className="card replay-event-list"><div className="card-heading"><div><span className="eyebrow">任务记录</span><h2>回放过程</h2></div></div>{events.data?.items.slice(-12).map((event) => <div className="replay-event" key={event.sequence}><span>{event.progress ?? job.data.progress}%</span><p>{event.message}</p></div>)}</section>
    <button className="button button-secondary back-button" onClick={() => navigate(`/datasets/${String(job.data.parameters.dataset_id)}/review`)}><ArrowLeft size={15} /> 返回数据质检</button>
  </div>;
}
