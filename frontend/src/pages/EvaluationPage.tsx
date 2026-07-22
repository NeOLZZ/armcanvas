import { AlertTriangle, Check, FlaskConical, Play, ShieldCheck } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import {
  useEvaluationPreflight,
  useHardwareProfiles,
  useModels,
  useStartEvaluation,
} from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";

export function EvaluationPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const models = useModels();
  const profiles = useHardwareProfiles();
  const [modelId, setModelId] = useState(params.get("model") ?? "");
  const [profileId, setProfileId] = useState("");
  const [repoId, setRepoId] = useState("user/rollout_armcanvas_eval");
  const [task, setTask] = useState("");
  const [episodes, setEpisodes] = useState(5);
  const [duration, setDuration] = useState(30);
  const [resetDuration, setResetDuration] = useState(10);
  const [confirmed, setConfirmed] = useState(false);
  const readyModels = useMemo(() => models.data?.items.filter((model) => ["ready", "uploaded"].includes(model.status)) ?? [], [models.data]);
  useEffect(() => { if (!modelId && readyModels.length) setModelId(readyModels[0].id); }, [modelId, readyModels]);
  const model = readyModels.find((item) => item.id === modelId);
  useEffect(() => { if (model) setProfileId(model.profile_id); }, [model]);
  const preflight = useEvaluationPreflight(modelId, profileId);
  const start = useStartEvaluation();

  if (models.isPending || profiles.isPending) return <LoadingPanel message="正在读取模型和硬件配置" />;
  return <div className="page-stack evaluation-page"><section className="page-hero compact-hero"><div><span className="eyebrow"><FlaskConical size={15} /> Phase 5 · 真机评估</span><h1>让模型运动前，把风险和记录准备好</h1><p>评估会创建独立 LeRobot 数据集；结束后由你逐段标记成功或失败，计算可追溯成功率。</p></div></section>
    <section className="card evaluation-wizard"><div className="evaluation-step"><span>1</span><div><h2>选择模型与原硬件</h2><p>只允许使用与训练数据来源一致的 Hardware Profile。</p><div className="training-form-grid"><label className="field">本地模型<select value={modelId} onChange={(event) => setModelId(event.target.value)}>{readyModels.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.policy_type.toUpperCase()}</option>)}</select></label><label className="field">硬件配置<select value={profileId} onChange={(event) => setProfileId(event.target.value)}>{profiles.data?.items.map((profile) => <option key={profile.id} value={profile.id}>{profile.name}</option>)}</select></label></div><div className="schema-check-list">{preflight.data?.checks.map((check) => <div key={check.code} className={check.passed ? "passed" : "blocked"}>{check.passed ? <Check size={14} /> : <AlertTriangle size={14} />}<span><strong>{check.title}</strong><small>{check.summary}</small></span></div>)}</div></div></div>
      <div className="evaluation-step"><span>2</span><div><h2>定义评估回合</h2><p>每一段都会保存相机、状态和模型动作，可回到数据页复盘。</p><div className="training-form-grid"><label className="field">评估数据集标识<input value={repoId} onChange={(event) => setRepoId(event.target.value)} placeholder="用户名/rollout_名称" /></label><label className="field field-wide">任务描述<input value={task} onChange={(event) => setTask(event.target.value)} placeholder="例如：把红色方块放进左侧盒子" /></label><label className="field">Episode 数量<input type="number" min={1} max={100} value={episodes} onChange={(event) => setEpisodes(Number(event.target.value))} /></label><label className="field">单段最长秒数<input type="number" min={2} value={duration} onChange={(event) => setDuration(Number(event.target.value))} /></label><label className="field">场景复位秒数<input type="number" min={0} value={resetDuration} onChange={(event) => setResetDuration(Number(event.target.value))} /></label></div></div></div>
      <div className="evaluation-step danger-step"><span>3</span><div><h2>确认真实运动安全</h2><div className="danger-callout"><AlertTriangle size={19} /><p>模型行为不可预测。移除人员和易损物，限制关节活动范围，并把手放在舵机电源开关旁。网页停止不能替代物理断电。</p></div><label className={`motion-confirm${confirmed ? " confirmed" : ""}`}><input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} /><span>{confirmed ? <Check size={17} /> : <ShieldCheck size={17} />}</span><div><strong>我已清空工作区并准备物理断电</strong><p>启动后还有最后一次浏览器确认，确认前不会连接机械臂。</p></div></label><button className="button button-danger evaluation-start" disabled={!confirmed || !preflight.data?.compatible || !task || !repoId || start.isPending} onClick={() => start.mutate({ model_id: modelId, profile_id: profileId, repo_id: repoId, task, num_episodes: episodes, episode_duration_s: duration, reset_duration_s: resetDuration }, { onSuccess: (job) => navigate(`/evaluation/session?job=${job.id}`) })}><Play size={16} /> 创建评估并进入最终确认</button>{start.error && <ErrorPanel error={start.error} />}</div></div>
    </section>{!readyModels.length && <section className="card empty-datasets"><FlaskConical size={34} /><h2>还没有可评估模型</h2><p>先完成一次训练并生成完整检查点。</p><button className="button button-primary" onClick={() => navigate("/training")}>去训练</button></section>}</div>;
}
