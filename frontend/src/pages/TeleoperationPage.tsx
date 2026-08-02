import { Activity, AlertTriangle, ArrowRight, Check, Hand, ShieldAlert, StopCircle } from "lucide-react";
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { useHardwarePreflight, useHardwareProfiles, useHardwareProgress, useStartHardwareJob } from "../api/queries";
import { ErrorPanel } from "../components/Feedback";

export function TeleoperationPage() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const profiles = useHardwareProfiles();
  const profileId = params.get("profile") ?? profiles.data?.items[0]?.id;
  const preflight = useHardwarePreflight(profileId);
  const progress = useHardwareProgress(profileId);
  const start = useStartHardwareJob();
  const [confirmed, setConfirmed] = useState(false);
  const calibrationCheckpoints = progress.data?.checkpoints.filter((item) => item.operation === "calibrate") ?? [];
  const calibrated = calibrationCheckpoints.length === 2 && calibrationCheckpoints.every((item) => item.completed);
  const canStart = Boolean(confirmed && calibrated && preflight.data?.ready && preflight.data.hardware_writes_enabled);

  const begin = () => {
    if (!profileId) return;
    start.mutate({ operation: "teleoperate", profileId }, { onSuccess: (job) => navigate(`/operate/session?job=${job.id}&profile=${profileId}`) });
  };

  return <div className="page-stack narrow-page teleop-page">
    <section className="page-hero compact-hero"><div><span className="eyebrow"><Activity size={15} /> Phase 2 · 第 5 步</span><h1>用 Leader 控制 Follower</h1><p>遥操作以 30Hz 运行，每个关节单次目标变化限制为 5°。点击安全停止后，子进程会断开两条臂并卸载 Follower 扭矩。</p></div></section>
    {profiles.error && <ErrorPanel error={profiles.error} retry={() => void profiles.refetch()} />}
    {!profiles.isPending && !profiles.data?.items.length && <div className="blocker-box"><AlertTriangle size={18} /><div><strong>还没有硬件配置</strong><p>必须先完成硬件设置与两条臂的校准。</p><button className="text-button" onClick={() => navigate("/setup/hardware")}>从硬件设置开始 <ArrowRight size={14} /></button></div></div>}
    {profiles.data?.items.length ? <label className="profile-picker"><span>当前硬件配置</span><select value={profileId} onChange={(event) => { setConfirmed(false); setParams({ profile: event.target.value }); }}>{profiles.data.items.map((profile) => <option key={profile.id} value={profile.id}>{profile.name}</option>)}</select></label> : null}
    {profileId && !calibrated && <div className="blocker-box"><AlertTriangle size={18} /><div><strong>两条臂还没有完成校准</strong><p>遥操作之前必须有 Leader 和 Follower 的成功校准记录。</p><button className="text-button" onClick={() => navigate(`/setup/calibration?profile=${profileId}`)}>前往校准 <ArrowRight size={14} /></button></div></div>}
    {preflight.data && (!preflight.data.ready || !preflight.data.hardware_writes_enabled || preflight.data.warnings.length > 0) && <div className="blocker-box"><ShieldAlert size={18} /><div><strong>{preflight.data.ready && preflight.data.hardware_writes_enabled ? "请核对当前端口映射" : "硬件前置检查未通过"}</strong>{preflight.data.blockers.map((item) => <p key={item}>{item}</p>)}{preflight.data.warnings.map((item) => <p key={item}>{item}</p>)}</div></div>}
    {preflight.error && <ErrorPanel error={preflight.error} retry={() => void preflight.refetch()} />}
    {progress.error && <ErrorPanel error={progress.error} retry={() => void progress.refetch()} />}
    <section className="card teleop-safety-card"><div className="teleop-diagram"><span><Hand size={24} /><strong>Leader</strong><small>你用手移动</small></span><ArrowRight size={25} /><span><Activity size={24} /><strong>Follower</strong><small>跟随目标位置</small></span></div><ul><li><Check size={14} /> 从小幅度、低速动作开始</li><li><Check size={14} /> 不要把手放在关节夹点</li><li><Check size={14} /> 运动方向异常立即物理断电</li></ul></section>
    <label className={`motion-confirm ${confirmed ? "confirmed" : ""}`}><input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} /><span><StopCircle size={20} /></span><div><strong>我已清空工作区，并能立即物理断电</strong><p>这个勾选只对本次启动有效。</p></div></label>
    {start.error && <ErrorPanel error={start.error} />}
    <button className="button button-danger teleop-start" disabled={!canStart || start.isPending} onClick={begin}><Activity size={17} /> {start.isPending ? "正在连接…" : "开始真实遥操作"}</button>
    <p className="technical-footnote">运行后进入专用遥操作页面，可同时查看实时相机画面、六关节遥测并安全停止。</p>
  </div>;
}
