import { AlertTriangle, Check, Circle, Database, Flag, Keyboard, Play, RotateCcw, Square, Timer } from "lucide-react";
import { useEffect, useMemo } from "react";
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
  const waitingToRecord = stage === "waiting_to_record" && job.data?.state === "running";
  const recording = stage === "recording" && job.data?.state === "running";
  const active = Boolean(job.data && !terminalStates.has(job.data.state));
  const episode = latestCapture?.payload.episode;
  const remaining = latestCapture?.payload.remaining;

  const command = (action: "begin_episode" | "finish_episode" | "discard_episode" | "stop_session") => {
    if (jobId) send.mutate({ jobId, action });
  };

  useEffect(() => {
    const handleShortcut = (event: KeyboardEvent) => {
      if (event.code !== "Space" || event.repeat || event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return;
      const target = event.target;
      if (target instanceof HTMLElement && target.closest("input, textarea, select, button, [contenteditable='true']")) return;
      if (send.isPending || (!waitingToRecord && !recording)) return;
      event.preventDefault();
      if (!jobId) return;
      send.mutate({ jobId, action: waitingToRecord ? "begin_episode" : "finish_episode" });
    };
    window.addEventListener("keydown", handleShortcut);
    return () => window.removeEventListener("keydown", handleShortcut);
  }, [jobId, recording, send, waitingToRecord]);

  if (!jobId) return <div className="card not-found"><AlertTriangle size={30} /><h1>缺少采集任务</h1><p>请从数据采集页启动一次采集。</p><button className="button button-primary" onClick={() => navigate("/capture")}>返回数据采集</button></div>;

  return <div className="page-stack narrow-page capture-session-page">
    <section className="page-hero compact-hero"><div><span className="eyebrow"><Timer size={15} /> 遥操作采集会话</span><h1>{job.data?.title ?? "正在恢复采集任务"}</h1><p>Leader 始终遥操作 Follower；按一次空格开始当前 episode，再按一次空格结束并保存。异常中断不会保存未完成片段。</p></div>{job.data && <StatusPill kind="job" value={job.data.state} />}</section>
    {job.isPending && <LoadingPanel message="正在恢复采集状态" />}
    {job.error && <ErrorPanel error={job.error} retry={() => void job.refetch()} />}
    {job.data && <>
      <section className={`capture-live-card card stage-${stage}`}>
        <div className="capture-live-icon">{recording ? <Circle size={28} fill="currentColor" /> : stage === "countdown" ? <Timer size={28} /> : waitingToRecord ? <Keyboard size={28} /> : <Database size={28} />}</div>
        <div className="capture-live-copy"><span className="section-kicker">当前状态</span><h2>{job.data.message}</h2><p>{stage === "countdown" ? `请把手放回 Leader，${remaining ?? "—"} 秒后开始录制。` : recording ? `正在录制第 ${episode ?? "—"} 个 episode；完成动作后按空格结束并保存。` : waitingToRecord ? `Follower 仍在跟随 Leader。场景准备好后按空格开始第 ${episode ?? "—"} 个 episode。` : stage === "resetting" ? "保持遥操作，把物体和机械臂恢复到起始位置；系统随后会等待你按空格。" : "系统正在连接、保存或完成数据，请不要拔线。"}</p></div>
        <strong className="capture-progress-number">{job.data.progress}%</strong>
        <div className="large-progress"><i style={{ width: `${job.data.progress}%` }} /></div>
      </section>
      <section className="capture-controls card">
        <div><span className="section-kicker">键盘控制</span><h2>空格键控制每段的开始与结束</h2><p>快捷键只在当前页面且输入框未聚焦时生效。采集进程同时执行遥操作、读取相机并写入数据。</p></div>
        <div className={`capture-shortcut ${recording ? "recording" : waitingToRecord ? "ready" : ""}`}><Keyboard size={20} /><kbd>Space</kbd><span><strong>{waitingToRecord ? "开始录制" : recording ? "结束并保存" : "等待系统就绪"}</strong><small>{recording ? "当前 episode 正在写入" : "Leader → Follower 遥操作保持启用"}</small></span></div>
        <div className="capture-control-buttons">
          <button className="button button-primary" disabled={!waitingToRecord || send.isPending} onClick={() => command("begin_episode")}><Play size={16} /> 开始录制（空格）</button>
          <button className="button button-primary" disabled={!recording || send.isPending} onClick={() => command("finish_episode")}><Flag size={16} /> 结束并保存（空格）</button>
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
