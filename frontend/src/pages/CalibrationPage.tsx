import { AlertTriangle, ArrowRight, CheckCircle2, Circle, Cpu, Settings2, SlidersHorizontal } from "lucide-react";
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { useHardwarePreflight, useHardwareProfiles, useHardwareProgress, useStartHardwareJob } from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";

const operations = [
  { operation: "setup" as const, checkpoint: "setup_motors", role: "leader" as const, title: "1. Leader 舵机 ID 初始化", description: "按页面提示每次只连一个舵机，从夹爪到底座写入 ID 6→1。", icon: Settings2 },
  { operation: "setup" as const, checkpoint: "setup_motors", role: "follower" as const, title: "2. Follower 舵机 ID 初始化", description: "同样逐个连接 Follower 舵机，其他舵机必须保持断开。", icon: Settings2 },
  { operation: "calibrate" as const, checkpoint: "calibrate", role: "leader" as const, title: "3. 校准 Leader", description: "将各关节放在中间位置，再依次转动除 wrist_roll 外的关节到完整范围。", icon: SlidersHorizontal },
  { operation: "calibrate" as const, checkpoint: "calibrate", role: "follower" as const, title: "4. 校准 Follower", description: "校准时扭矩会被释放，请用手扶住机械臂，避免突然下落。", icon: SlidersHorizontal },
] as const;

export function CalibrationPage() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const profiles = useHardwareProfiles();
  const profileId = params.get("profile") ?? profiles.data?.items[0]?.id;
  const preflight = useHardwarePreflight(profileId);
  const progress = useHardwareProgress(profileId);
  const start = useStartHardwareJob();
  const [confirmed, setConfirmed] = useState(false);
  const canRun = Boolean(profileId && confirmed && preflight.data?.ready && preflight.data.hardware_writes_enabled);
  const calibrationCheckpoints = progress.data?.checkpoints.filter((item) => item.operation === "calibrate") ?? [];
  const calibrationComplete = calibrationCheckpoints.length === 2 && calibrationCheckpoints.every((item) => item.completed);

  const run = (operation: "setup" | "calibrate", role: "leader" | "follower") => {
    if (!profileId) return;
    start.mutate({ operation, profileId, role }, { onSuccess: (job) => navigate(`/tasks?job=${job.id}`) });
  };

  return (
    <div className="page-stack narrow-page calibration-page">
      <section className="page-hero compact-hero"><div><span className="eyebrow"><SlidersHorizontal size={15} /> Phase 2 · 第 3 步</span><h1>先初始化舵机，再校准两条臂</h1><p>这是交互式长任务。页面刷新不会结束任务，但你必须仔细核对当前提示再继续。</p></div></section>
      {profiles.isPending && <LoadingPanel message="正在读取硬件配置" />}
      {profiles.error && <ErrorPanel error={profiles.error} retry={() => void profiles.refetch()} />}
      {!profiles.isPending && !profiles.data?.items.length && <div className="blocker-box"><AlertTriangle size={18} /><div><strong>还没有硬件配置</strong><p>请先完成供电确认和端口绑定。</p><button className="text-button" onClick={() => navigate("/setup/hardware")}>前往硬件设置 <ArrowRight size={14} /></button></div></div>}
      {profiles.data?.items.length ? <label className="profile-picker"><span>当前硬件配置</span><select value={profileId} onChange={(event) => { setConfirmed(false); setParams({ profile: event.target.value }); }}>{profiles.data.items.map((profile) => <option key={profile.id} value={profile.id}>{profile.name} · {profile.leader_port} / {profile.follower_port}</option>)}</select></label> : null}
      {preflight.error && <ErrorPanel error={preflight.error} retry={() => void preflight.refetch()} />}
      {progress.error && <ErrorPanel error={progress.error} retry={() => void progress.refetch()} />}
      {preflight.data && (!preflight.data.ready || !preflight.data.hardware_writes_enabled || preflight.data.warnings.length > 0) && <div className="blocker-box"><AlertTriangle size={18} /><div><strong>{preflight.data.ready && preflight.data.hardware_writes_enabled ? "请核对当前端口映射" : "真实操作尚未解锁"}</strong>{preflight.data.blockers.map((item) => <p key={item}>{item}</p>)}{preflight.data.warnings.map((item) => <p key={item}>{item}</p>)}{!preflight.data.hardware_writes_enabled && <code>./scripts/dev_hardware.sh armcanvas --confirm-real-hardware</code>}</div></div>}
      <label className={`motion-confirm ${confirmed ? "confirmed" : ""}`}><input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} /><span><Cpu size={19} /></span><div><strong>我已断电检查接线，并准备好物理断电</strong><p>舵机初始化会写入 ID/波特率；校准会写入零点和量程。</p></div></label>
      <div className="operation-list">
        {operations.map((item) => {
          const checkpoint = progress.data?.checkpoints.find((entry) => entry.operation === item.checkpoint && entry.role === item.role);
          const setupCompleted = progress.data?.checkpoints.find((entry) => entry.operation === "setup_motors" && entry.role === item.role)?.completed ?? false;
          const prerequisiteCompleted = item.operation === "setup" || setupCompleted;
          const Icon = item.icon;
          return <section className="operation-card card" key={`${item.operation}-${item.role}`}><span className="operation-icon"><Icon size={21} /></span><div><div className="operation-title"><h2>{item.title}</h2>{checkpoint?.completed ? <span className="done"><CheckCircle2 size={14} /> 已完成</span> : <span><Circle size={12} /> 待执行</span>}</div><p>{item.description}</p>{!prerequisiteCompleted && <p className="operation-prerequisite">先完成同一条臂的舵机 ID 初始化，才会解锁校准。</p>}<button className="button button-secondary" disabled={!canRun || !prerequisiteCompleted || start.isPending} onClick={() => run(item.operation, item.role)}>{checkpoint?.completed ? "重新执行" : "开始"} <ArrowRight size={15} /></button></div></section>;
        })}
      </div>
      {start.error && <ErrorPanel error={start.error} />}
      <button className="button button-primary" disabled={!calibrationComplete} onClick={() => navigate(`/setup/camera?profile=${profileId}`)}>下一步：配置相机 <ArrowRight size={16} /></button>
    </div>
  );
}
