import { Activity, AlertTriangle, ArrowLeft, Camera, Circle, Square } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { cameraPreviewUrl } from "../api/client";
import { useCameraConfigs, useCancelJob, useJob, useJobEvents, useJobStream } from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";
import { StatusPill } from "../components/StatusPill";
import { formatTime, terminalStates } from "../lib/format";

type Telemetry = {
  leader?: Record<string, number>;
  follower?: Record<string, number>;
  loop_ms?: number;
};

export function TeleoperationSessionPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const jobId = params.get("job") ?? undefined;
  const job = useJob(jobId);
  const events = useJobEvents(jobId);
  const cancel = useCancelJob();
  useJobStream(jobId);
  const profileId = typeof job.data?.parameters.profile_id === "string" ? job.data.parameters.profile_id : undefined;
  const cameras = useCameraConfigs(profileId);
  const [cameraId, setCameraId] = useState("");
  const [previewError, setPreviewError] = useState("");
  const telemetry = useMemo(() => [...(events.data?.items ?? [])].reverse().find((event) => event.kind === "telemetry")?.payload as Telemetry | undefined, [events.data]);

  if (!jobId) return <ErrorPanel error={new Error("遥操作会话地址缺少任务 ID")} />;
  if (job.isPending) return <LoadingPanel message="正在恢复遥操作会话" />;
  if (job.error || !job.data) return <ErrorPanel error={job.error ?? new Error("遥操作任务不存在")} retry={() => void job.refetch()} />;

  const terminal = terminalStates.has(job.data.state);
  const effectiveCameraId = cameraId || cameras.data?.items[0]?.id || "";
  const selectedCamera = cameras.data?.items.find((item) => item.id === effectiveCameraId);

  return <div className="page-stack teleoperation-session-page">
    <section className="page-hero compact-hero">
      <div><span className="eyebrow"><Activity size={15} /> 实时遥操作</span><h1>画面、Leader 和 Follower 同屏查看</h1><p>相机画面只用于观察，不参与控制。出现异常运动时请直接物理断电，不要只依赖网页按钮。</p></div>
      <StatusPill kind="job" value={job.data.state} />
    </section>

    <div className="teleoperation-live-layout">
      <section className="card teleoperation-camera-card">
        <div className="card-heading"><div><span className="section-kicker">实时画面</span><h2>{selectedCamera?.name ?? "尚未配置相机"}</h2></div>{(cameras.data?.items.length ?? 0) > 1 && <select aria-label="选择实时相机" value={effectiveCameraId} onChange={(event) => { setPreviewError(""); setCameraId(event.target.value); }}>{cameras.data?.items.map((camera) => <option key={camera.id} value={camera.id}>{camera.name}</option>)}</select>}</div>
        {effectiveCameraId && !terminal ? <div className="teleoperation-preview"><img key={effectiveCameraId} src={cameraPreviewUrl(effectiveCameraId)} alt={`${selectedCamera?.name ?? "相机"} 实时画面`} onLoad={() => setPreviewError("")} onError={() => setPreviewError("实时画面连接失败，请确认相机未被其他程序占用。")}/><span><i /> 实时</span></div> : <div className="teleoperation-preview-empty"><Camera size={34} /><strong>{terminal ? "遥操作已结束，实时画面已关闭" : "没有可用的相机配置"}</strong>{!terminal && <button className="text-button" onClick={() => navigate(`/setup/camera?profile=${profileId ?? ""}`)}>前往相机设置</button>}</div>}
        {previewError && <p className="inline-error">{previewError}</p>}
        {cameras.error && <ErrorPanel error={cameras.error} retry={() => void cameras.refetch()} />}
      </section>

      <section className="card teleoperation-control-card">
        <div className="card-heading"><div><span className="section-kicker">机械臂状态</span><h2>{job.data.message}</h2></div><strong>{telemetry?.loop_ms ?? "—"} ms</strong></div>
        {telemetry ? <div className="joint-grid">{Object.entries(telemetry.leader ?? {}).map(([key, leaderValue]) => <div key={key}><strong>{key.replace(".pos", "")}</strong><span>Leader <b>{Number(leaderValue).toFixed(1)}°</b></span><span>Follower <b>{Number(telemetry.follower?.[key] ?? 0).toFixed(1)}°</b></span></div>)}</div> : <div className="telemetry-wait"><Activity size={25} /><p>正在等待第一组关节遥测…</p></div>}
        {!terminal && <button className="button button-danger teleoperation-stop" disabled={cancel.isPending} onClick={() => cancel.mutate(jobId)}><Square size={15} /> 安全停止遥操作</button>}
        {terminal && <button className="button button-secondary teleoperation-stop" onClick={() => navigate(`/operate?profile=${profileId ?? ""}`)}><ArrowLeft size={15} /> 返回遥操作</button>}
        {cancel.error && <ErrorPanel error={cancel.error} />}
        {job.data.error_message && <ErrorPanel error={new Error(job.data.error_message)} />}
      </section>
    </div>

    <section className="card teleoperation-events"><div className="card-heading"><div><span className="section-kicker">本次会话</span><h2>最近状态</h2></div></div>{events.data?.items.filter((event) => event.kind !== "telemetry").slice(-8).map((event) => <div key={event.sequence}><Circle size={7} fill="currentColor" /><p>{event.message}</p><time>{formatTime(event.created_at)}</time></div>)}{events.error && <ErrorPanel error={events.error} retry={() => void events.refetch()} />}</section>
    {!terminal && <div className="danger-callout"><AlertTriangle size={18} /><p>“安全停止”依赖软件和 USB 通信；机械臂动作异常时，第一选择始终是切断舵机电源。</p></div>}
  </div>;
}
