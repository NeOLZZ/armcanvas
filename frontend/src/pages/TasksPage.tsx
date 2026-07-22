import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  Check,
  Circle,
  Clock3,
  ListRestart,
  Play,
  RefreshCw,
  StopCircle,
  TerminalSquare,
} from "lucide-react";
import { useEffect, useMemo } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { useCancelJob, useCreateMockJob, useJob, useJobEvents, useJobs, useJobStream, useSendJobInput } from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";
import { StatusPill } from "../components/StatusPill";
import { formatTime, terminalStates } from "../lib/format";

export function TasksPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const jobs = useJobs();
  const selectedFromUrl = searchParams.get("job") ?? undefined;
  const selectedId = selectedFromUrl ?? jobs.data?.items[0]?.id;
  const job = useJob(selectedId);
  const events = useJobEvents(selectedId);
  const cancel = useCancelJob();
  const create = useCreateMockJob();
  const sendInput = useSendJobInput();
  useJobStream(selectedId);

  useEffect(() => {
    if (!selectedFromUrl && selectedId) setSearchParams({ job: selectedId }, { replace: true });
  }, [selectedFromUrl, selectedId, setSearchParams]);

  const canCancel = job.data && !terminalStates.has(job.data.state);
  const progressLabel = useMemo(() => {
    if (!job.data) return "尚未选择任务";
    return `${job.data.progress}% · ${job.data.message}`;
  }, [job.data]);
  const telemetry = useMemo(() => {
    const items = events.data?.items ?? [];
    return [...items].reverse().find((event) => event.kind === "telemetry")?.payload as
      | { leader?: Record<string, number>; follower?: Record<string, number>; loop_ms?: number }
      | undefined;
  }, [events.data]);
  const latestPrompt = useMemo(() => {
    const items = events.data?.items ?? [];
    return [...items].reverse().find((event) => event.kind === "user_prompt");
  }, [events.data]);
  const canRecalibrate = String(latestPrompt?.payload.raw ?? "").toLowerCase().includes("provided calibration file");

  const startMock = () => {
    create.mutate(undefined, {
      onSuccess: (created) => setSearchParams({ job: created.id }),
    });
  };

  return (
    <div className="tasks-page page-stack">
      <section className="page-hero compact-hero tasks-hero">
        <div>
          <span className="eyebrow"><Activity size={15} /> 刷新页面也不会丢失任务</span>
          <h1>任务中心</h1>
          <p>查看所有长任务的进度、结构化事件和最终状态。浏览器断线后会从上次事件序号继续。</p>
        </div>
        <button className="button button-primary" onClick={startMock} disabled={create.isPending}>
          <Play size={16} fill="currentColor" /> {create.isPending ? "正在创建…" : "新建 Mock 演示"}
        </button>
      </section>

      {create.error && <ErrorPanel error={create.error} />}
      <div className="tasks-layout">
        <aside className="job-list card">
          <div className="job-list-head"><div><span className="section-kicker">全部运行</span><h2>任务记录</h2></div><button className="icon-button" onClick={() => void jobs.refetch()} aria-label="刷新任务"><RefreshCw size={17} /></button></div>
          {jobs.isPending && <div className="inline-loading"><span className="mini-spinner" /> 正在读取任务…</div>}
          {jobs.error && <ErrorPanel error={jobs.error} retry={() => void jobs.refetch()} />}
          {!jobs.isPending && !jobs.data?.items.length && (
            <div className="empty-jobs"><ListRestart size={28} /><strong>还没有任务</strong><p>先运行一次 Mock 演示，体验进度和重连。</p></div>
          )}
          <div className="job-items">
            {jobs.data?.items.map((item) => (
              <button
                className={`job-list-item${selectedId === item.id ? " selected" : ""}`}
                key={item.id}
                onClick={() => setSearchParams({ job: item.id })}
              >
                <span className="job-type-icon"><TerminalSquare size={17} /></span>
                <span className="job-item-copy"><strong>{item.title}</strong><small>{formatTime(item.created_at)}</small></span>
                <StatusPill kind="job" value={item.state} />
                <span className="job-mini-progress"><i style={{ width: `${item.progress}%` }} /></span>
              </button>
            ))}
          </div>
        </aside>

        <section className="job-detail card">
          {!selectedId && <div className="empty-detail"><Clock3 size={32} /><h2>选择一个任务查看详情</h2><p>运行中的任务会实时显示进度。</p></div>}
          {selectedId && job.isPending && <LoadingPanel message="正在恢复任务状态" />}
          {job.error && <ErrorPanel error={job.error} retry={() => void job.refetch()} />}
          {job.data && (
            <>
              <div className="job-detail-head">
                <div><span className="section-kicker">{job.data.kind === "mock_full_workflow" ? "Mock Robot" : job.data.kind}</span><h2>{job.data.title}</h2><p>{formatTime(job.data.created_at)} 创建 · 事件 #{job.data.last_event_sequence}</p></div>
                <div className="job-head-actions"><StatusPill kind="job" value={job.data.state} />{job.data.kind === "so101_capture" && canCancel && <button className="button button-secondary" onClick={() => navigate(`/capture/session?job=${job.data!.id}`)}>打开采集控制页</button>}{canCancel && <button className="button button-danger" onClick={() => cancel.mutate(job.data!.id)} disabled={cancel.isPending}><StopCircle size={16} /> {job.data.kind === "so101_capture" ? "紧急中断" : "安全停止"}</button>}{terminalStates.has(job.data.state) && job.data.parameters.hardware_access && <button className="button button-secondary" onClick={() => navigate(job.data!.kind === "so101_capture" ? `/datasets?dataset=${String(job.data!.parameters.dataset_id)}` : job.data!.kind === "so101_teleoperate" ? `/operate?profile=${String(job.data!.parameters.profile_id)}` : `/setup/calibration?profile=${String(job.data!.parameters.profile_id)}`)}><ArrowLeft size={15} /> {job.data.kind === "so101_capture" ? "查看数据集" : job.data.kind === "so101_teleoperate" ? "返回遥操作" : "返回校准流程"}</button>}</div>
              </div>
              <div className="job-progress-panel">
                <div className="job-progress-copy"><strong>{job.data.progress}%</strong><span>{progressLabel}</span></div>
                <div className="large-progress"><i style={{ width: `${job.data.progress}%` }} /></div>
                <div className={`job-safety-line ${job.data.parameters.hardware_access ? "hardware-active" : ""}`}><Check size={14} /> {job.data.parameters.hardware_access ? "真实硬件访问：已启用 · 这是机械臂任务" : "真实硬件访问：未启用 · 不会访问机械臂"}</div>
              </div>

              {job.data.state === "waiting_for_user" && (
                <div className="job-input-panel">
                  <AlertTriangle size={20} />
                  <div><strong>任务正在等待你</strong><p>仔细阅读最新一条时间线提示，完成接线或移动后再继续。</p></div>
                  <button className="button button-secondary" disabled={sendInput.isPending} onClick={() => sendInput.mutate({ jobId: job.data!.id, action: "continue" })}>我已完成，继续</button>
                  {job.data.kind === "so101_calibrate" && canRecalibrate && <button className="text-button" disabled={sendInput.isPending} onClick={() => sendInput.mutate({ jobId: job.data!.id, action: "recalibrate" })}>忽略旧校准，重新开始</button>}
                </div>
              )}
              {sendInput.error && <ErrorPanel error={sendInput.error} />}

              {telemetry && (
                <div className="telemetry-panel">
                  <div className="card-heading"><div><span className="section-kicker">实时遥测</span><h3>Leader / Follower 关节位置</h3></div><span>{telemetry.loop_ms ?? "—"} ms</span></div>
                  <div className="joint-grid">
                    {Object.entries(telemetry.leader ?? {}).map(([key, leaderValue]) => <div key={key}><strong>{key.replace(".pos", "")}</strong><span>Leader <b>{Number(leaderValue).toFixed(1)}°</b></span><span>Follower <b>{Number(telemetry.follower?.[key] ?? 0).toFixed(1)}°</b></span></div>)}
                  </div>
                </div>
              )}

              <div className="event-heading"><div><span className="section-kicker">实时更新</span><h3>任务时间线</h3></div><span className="stream-indicator"><i /> WebSocket + 补拉</span></div>
              {events.isPending && <div className="inline-loading"><span className="mini-spinner" /> 正在读取事件…</div>}
              <div className="event-timeline">
                {events.data?.items.map((event, index) => (
                  <div className={`event-item event-${event.level}`} key={event.sequence}>
                    <span className="event-marker">
                      {event.level === "warning" ? <AlertTriangle size={14} /> : event.progress === 100 ? <Check size={14} /> : <Circle size={8} fill="currentColor" />}
                    </span>
                    <span className="event-line" aria-hidden="true" />
                    <div className="event-copy"><div><strong>{event.message}</strong><time>{formatTime(event.created_at)}</time></div><p>事件 #{event.sequence}{event.payload.step ? ` · ${String(event.payload.step)}` : ""}</p></div>
                    {typeof event.progress === "number" && <span className="event-progress">{event.progress}%</span>}
                    {index === (events.data?.items.length ?? 0) - 1 && !terminalStates.has(job.data.state) && <span className="current-event">当前</span>}
                  </div>
                ))}
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
