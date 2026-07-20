import {
  Activity,
  AlertTriangle,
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
import { useSearchParams } from "react-router-dom";

import { useCancelJob, useCreateMockJob, useJob, useJobEvents, useJobs, useJobStream } from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";
import { StatusPill } from "../components/StatusPill";
import { formatTime, terminalStates } from "../lib/format";

export function TasksPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const jobs = useJobs();
  const selectedFromUrl = searchParams.get("job") ?? undefined;
  const selectedId = selectedFromUrl ?? jobs.data?.items[0]?.id;
  const job = useJob(selectedId);
  const events = useJobEvents(selectedId);
  const cancel = useCancelJob();
  const create = useCreateMockJob();
  useJobStream(selectedId);

  useEffect(() => {
    if (!selectedFromUrl && selectedId) setSearchParams({ job: selectedId }, { replace: true });
  }, [selectedFromUrl, selectedId, setSearchParams]);

  const canCancel = job.data && !terminalStates.has(job.data.state);
  const progressLabel = useMemo(() => {
    if (!job.data) return "尚未选择任务";
    return `${job.data.progress}% · ${job.data.message}`;
  }, [job.data]);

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
                <div className="job-head-actions"><StatusPill kind="job" value={job.data.state} />{canCancel && <button className="button button-danger" onClick={() => cancel.mutate(job.data!.id)} disabled={cancel.isPending}><StopCircle size={16} /> 安全停止</button>}</div>
              </div>
              <div className="job-progress-panel">
                <div className="job-progress-copy"><strong>{job.data.progress}%</strong><span>{progressLabel}</span></div>
                <div className="large-progress"><i style={{ width: `${job.data.progress}%` }} /></div>
                <div className="job-safety-line"><Check size={14} /> hardware_access = false · 不会访问真实机械臂</div>
              </div>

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
