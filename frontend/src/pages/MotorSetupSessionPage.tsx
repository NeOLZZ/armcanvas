import { AlertTriangle, ArrowLeft, Check, Circle, PlugZap, Square } from "lucide-react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { useCancelJob, useJob, useJobEvents, useJobStream, useSendJobInput } from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";
import { StatusPill } from "../components/StatusPill";
import { formatTime, terminalStates } from "../lib/format";

export function MotorSetupSessionPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const jobId = params.get("job") ?? undefined;
  const job = useJob(jobId);
  const events = useJobEvents(jobId);
  const send = useSendJobInput();
  const cancel = useCancelJob();
  useJobStream(jobId);

  if (!jobId) return <ErrorPanel error={new Error("舵机初始化地址缺少任务 ID")} />;
  if (job.isPending) return <LoadingPanel message="正在恢复舵机初始化状态" />;
  if (job.error || !job.data) return <ErrorPanel error={job.error ?? new Error("舵机初始化任务不存在")} retry={() => void job.refetch()} />;

  const profileId = String(job.data.parameters.profile_id ?? "");
  const role = job.data.parameters.role === "leader" ? "Leader" : "Follower";
  const terminal = terminalStates.has(job.data.state);

  return <div className="page-stack narrow-page motor-setup-session-page">
    <section className="page-hero compact-hero">
      <div><span className="eyebrow"><PlugZap size={15} /> 舵机 ID 初始化</span><h1>按提示逐个连接 {role} 舵机</h1><p>每次只连接页面指出的一个舵机。刷新页面不会结束后台任务；接线前必须先切断舵机电源。</p></div>
      <StatusPill kind="job" value={job.data.state} />
    </section>

    <section className="card motor-setup-live">
      <span>{terminal ? <Check size={24} /> : <PlugZap size={24} />}</span>
      <div><small>{job.data.title}</small><h2>{job.data.message}</h2><p>当前进度 {job.data.progress}%</p></div>
      <strong>{job.data.progress}%</strong>
      <div className="progress-track"><span style={{ width: `${job.data.progress}%` }} /></div>
    </section>

    {job.data.state === "waiting_for_user" && <section className="card motor-prompt-card">
      <AlertTriangle size={23} />
      <div><h2>断电后完成当前接线</h2><p>只保留页面提示的舵机，其他舵机断开。接好后重新供电，再点击继续。</p></div>
      <button className="button button-primary" disabled={send.isPending} onClick={() => send.mutate({ jobId, action: "continue" })}>我已按提示接好，继续</button>
    </section>}

    {(send.error || cancel.error) && <ErrorPanel error={send.error ?? cancel.error ?? new Error("操作失败")} />}
    {job.data.error_message && <ErrorPanel error={new Error(job.data.error_message)} />}

    <section className="card motor-event-card">
      <div className="card-heading"><div><span className="section-kicker">当前初始化记录</span><h2>页面提示</h2></div></div>
      <div className="event-timeline">{events.data?.items.slice(-12).map((event) => <div className={`event-item event-${event.level}`} key={event.sequence}><span className="event-marker">{event.level === "warning" ? <AlertTriangle size={14} /> : event.progress === 100 ? <Check size={14} /> : <Circle size={8} fill="currentColor" />}</span><span className="event-line" /><div className="event-copy"><div><strong>{event.message}</strong><time>{formatTime(event.created_at)}</time></div><p>步骤记录 #{event.sequence}</p></div></div>)}</div>
    </section>

    <div className="session-actions">
      {!terminal && <button className="button button-danger" disabled={cancel.isPending} onClick={() => cancel.mutate(jobId)}><Square size={14} /> 安全停止初始化</button>}
      {terminal && <button className="button button-primary" onClick={() => navigate(`/setup/calibration?profile=${profileId}`)}><ArrowLeft size={15} /> 返回舵机与校准</button>}
    </div>
  </div>;
}
