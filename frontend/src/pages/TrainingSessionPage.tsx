import { BarChart3, Box, Check, Cpu, Square } from "lucide-react";
import { useMemo } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { useCancelJob, useJob, useJobEvents, useJobStream } from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";
import { StatusPill } from "../components/StatusPill";
import { terminalStates } from "../lib/format";

export function TrainingSessionPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const jobId = params.get("job") ?? undefined;
  const job = useJob(jobId);
  const events = useJobEvents(jobId);
  const cancel = useCancelJob();
  useJobStream(jobId);
  const metrics = useMemo(() => events.data?.items.filter((event) => event.kind === "training_state" && event.payload.event === "metrics") ?? [], [events.data]);
  const latest = metrics.at(-1)?.payload as Record<string, number> | undefined;
  const terminal = job.data ? terminalStates.has(job.data.state) : false;

  if (!jobId) return <ErrorPanel error={new Error("训练会话地址缺少任务 ID")} />;
  if (job.isPending) return <LoadingPanel message="正在恢复训练任务" />;
  if (job.error || !job.data) return <ErrorPanel error={job.error ?? new Error("训练任务不存在")} />;
  return <div className="page-stack training-session-page">
    <section className="page-hero compact-hero"><div><span className="eyebrow"><BarChart3 size={15} /> Phase 5 · 训练会话</span><h1>刷新页面不会中断后台训练</h1><p>指标、日志、检查点和最终模型都绑定到同一个持久化任务。</p></div><StatusPill kind="job" value={job.data.state} /></section>
    <section className="card training-live"><span>{terminal ? <Check size={24} /> : <Cpu size={24} />}</span><div><small>{job.data.title}</small><h2>{job.data.message}</h2><p>{String(job.data.parameters.policy_type).toUpperCase()} · {String(job.data.parameters.device)} · 目标 {Number(job.data.parameters.steps).toLocaleString()} 步</p></div><strong>{job.data.progress}%</strong><div className="progress-track"><span style={{ width: `${job.data.progress}%` }} /></div></section>
    <div className="metric-cards"><div className="card"><small>当前 step</small><strong>{latest?.step?.toLocaleString() ?? "—"}</strong></div><div className="card"><small>Loss</small><strong>{latest?.loss?.toFixed(4) ?? "—"}</strong></div><div className="card"><small>Gradient norm</small><strong>{latest?.grad_norm?.toFixed(4) ?? "—"}</strong></div><div className="card"><small>Learning rate</small><strong>{latest?.learning_rate?.toExponential(2) ?? "—"}</strong></div></div>
    <section className="card metric-history"><div className="card-heading"><div><span className="eyebrow">实时指标</span><h2>Loss 记录</h2></div></div><div className="metric-bars">{metrics.slice(-40).map((event) => { const payload = event.payload as Record<string, number>; const max = Math.max(...metrics.slice(-40).map((item) => Number(item.payload.loss) || 0), 0.001); return <span key={event.sequence} style={{ height: `${Math.max(4, (Number(payload.loss) / max) * 100)}%` }} title={`step ${payload.step}: ${payload.loss}`} />; })}</div></section>
    <section className="card training-log"><div className="card-heading"><div><span className="eyebrow">过程记录</span><h2>最近事件</h2></div></div>{events.data?.items.slice(-16).map((event) => <div key={event.sequence}><span>{event.sequence}</span><p>{event.message}</p></div>)}</section>
    <div className="session-actions">{!terminal && <button className="button button-danger" disabled={cancel.isPending} onClick={() => cancel.mutate(jobId)}><Square size={14} /> 请求停止并保留已有检查点</button>}{terminal && <button className="button button-primary" onClick={() => navigate("/models")}><Box size={15} /> 查看模型与检查点</button>}</div>{cancel.error && <ErrorPanel error={cancel.error} />}{job.data.error_message && <ErrorPanel error={new Error(job.data.error_message)} />}
  </div>;
}
