import { AlertTriangle, Check, Circle, Database, Flag, RotateCcw, Square, Timer } from "lucide-react";
import { useMemo } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { useDataset, useJob, useJobEvents, useJobStream, useSendJobInput } from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";
import { StatusPill } from "../components/StatusPill";
import { formatTime, terminalStates } from "../lib/format";

export function CaptureSessionPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const jobId = params.get("job") ?? undefined;
  const job = useJob(jobId);
  const events = useJobEvents(jobId);
  const send = useSendJobInput();
  useJobStream(jobId);
  const datasetId = typeof job.data?.parameters.dataset_id === "string" ? job.data.parameters.dataset_id : undefined;
  const dataset = useDataset(datasetId);
  const latestCapture = useMemo(() => {
    const items = events.data?.items ?? [];
    return [...items].reverse().find((event) => event.kind === "capture_state");
  }, [events.data]);
  const stage = String(latestCapture?.payload.event ?? "preparing");
  const recording = stage === "recording" && job.data?.state === "running";
  const active = Boolean(job.data && !terminalStates.has(job.data.state));
  const episode = latestCapture?.payload.episode;
  const remaining = latestCapture?.payload.remaining;

  const command = (action: "finish_episode" | "discard_episode" | "stop_session") => {
    if (jobId) send.mutate({ jobId, action });
  };

  if (!jobId) return <div className="card not-found"><AlertTriangle size={30} /><h1>缺少采集任务</h1><p>请从数据采集页启动一次采集。</p><button className="button button-primary" onClick={() => navigate("/capture")}>返回数据采集</button></div>;

  return <div className="page-stack narrow-page capture-session-page">
    <section className="page-hero compact-hero"><div><span className="eyebrow"><Timer size={15} /> 采集会话</span><h1>{job.data?.title ?? "正在恢复采集任务"}</h1><p>只有明确点击“提前完成”才会保存当前片段；丢弃、正常停止或异常中断都不会把未完成片段算作成功 episode。</p></div>{job.data && <StatusPill kind="job" value={job.data.state} />}</section>
    {job.isPending && <LoadingPanel message="正在恢复采集状态" />}
    {job.error && <ErrorPanel error={job.error} retry={() => void job.refetch()} />}
    {job.data && <>
      <section className={`capture-live-card card stage-${stage}`}>
        <div className="capture-live-icon">{recording ? <Circle size={28} fill="currentColor" /> : stage === "countdown" ? <Timer size={28} /> : <Database size={28} />}</div>
        <div className="capture-live-copy"><span className="section-kicker">当前状态</span><h2>{job.data.message}</h2><p>{stage === "countdown" ? `请摆好双臂和场景，${remaining ?? "—"} 秒后自动开始。` : recording ? `正在录制第 ${episode ?? "—"} 个 episode。动作完成后可提前保存。` : stage === "resetting" ? "保持遥操作，尽快把物体和机械臂恢复到起始位置。" : "系统正在连接、保存或完成数据，请不要拔线。"}</p></div>
        <strong className="capture-progress-number">{job.data.progress}%</strong>
        <div className="large-progress"><i style={{ width: `${job.data.progress}%` }} /></div>
      </section>
      <section className="capture-controls card">
        <div><span className="section-kicker">浏览器控制</span><h2>这个 episode 怎么处理？</h2><p>正式采集期间相机由采集进程独占，因此这里不重复打开预览。</p></div>
        <div className="capture-control-buttons">
          <button className="button button-primary" disabled={!recording || send.isPending} onClick={() => command("finish_episode")}><Flag size={16} /> 提前完成并保存</button>
          <button className="button button-secondary" disabled={!recording || send.isPending} onClick={() => command("discard_episode")}><RotateCcw size={16} /> 丢弃并重录本段</button>
          <button className="button button-danger" disabled={!active || send.isPending || job.data.state === "finalizing"} onClick={() => command("stop_session")}><Square size={15} /> 正常停止并完成数据集</button>
        </div>
        {send.error && <ErrorPanel error={send.error} />}
      </section>
      {terminalStates.has(job.data.state) && <section className="next-step-card"><div><span className="step-complete"><Check size={18} /></span><div><strong>{job.data.state === "succeeded" ? "采集会话已经安全结束" : "采集已停止，请先查看失败原因"}</strong><p>已保存的 episode 会保留；未保存片段不会计入。</p></div></div><button className="button button-primary" onClick={() => navigate(datasetId ? `/datasets?dataset=${datasetId}` : "/datasets")}><Database size={15} /> 查看本地数据集</button></section>}
      {dataset.data && <section className="session-dataset-strip"><span><small>数据集</small><strong>{dataset.data.repo_id}</strong></span><span><small>本次 / 计划</small><strong>{dataset.data.last_session_saved_episodes} / {dataset.data.last_session_planned_episodes} 段</strong></span><span><small>总计 / 状态</small><strong>{dataset.data.num_episodes} 段 · {dataset.data.status}</strong></span></section>}
      <section className="card capture-timeline"><div className="card-heading"><div><span className="section-kicker">可追溯记录</span><h2>episode 时间线</h2></div></div><div className="event-timeline">{events.data?.items.filter((event) => event.kind === "capture_state" || event.kind === "user_input" || event.level !== "info").map((event) => <div className={`event-item event-${event.level}`} key={event.sequence}><span className="event-marker">{event.level === "warning" ? <AlertTriangle size={14} /> : <Circle size={8} fill="currentColor" />}</span><span className="event-line" /><div className="event-copy"><div><strong>{event.message}</strong><time>{formatTime(event.created_at)}</time></div><p>事件 #{event.sequence}</p></div></div>)}</div></section>
    </>}
  </div>;
}
