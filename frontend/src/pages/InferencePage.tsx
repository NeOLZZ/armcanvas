import { AlertTriangle, Bot, Check, Play, ShieldCheck } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import {
  useHardwareProfiles,
  useInferencePreflight,
  useModels,
  useStartInference,
} from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";

export function InferencePage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const models = useModels();
  const profiles = useHardwareProfiles();
  const [modelId, setModelId] = useState(params.get("model") ?? "");
  const [profileId, setProfileId] = useState("");
  const [repoId, setRepoId] = useState("user/inference_armcanvas_task");
  const [task, setTask] = useState("");
  const [episodes, setEpisodes] = useState(1);
  const [duration, setDuration] = useState(30);
  const [resetDuration, setResetDuration] = useState(10);
  const [confirmed, setConfirmed] = useState(false);
  const readyModels = useMemo(
    () =>
      models.data?.items.filter((model) => ["ready", "uploaded"].includes(model.status)) ?? [],
    [models.data],
  );

  const selectedModelId = modelId || readyModels[0]?.id || "";
  const model = readyModels.find((item) => item.id === selectedModelId);
  const selectedProfileId = profileId || model?.profile_id || "";
  const preflight = useInferencePreflight(selectedModelId, selectedProfileId);
  const start = useStartInference();

  if (models.isPending || profiles.isPending) {
    return <LoadingPanel message="正在读取模型和硬件配置" />;
  }

  return (
    <div className="page-stack evaluation-page">
      <section className="page-hero compact-hero">
        <div>
          <span className="eyebrow"><Bot size={15} /> Phase 5 · 模型推理</span>
          <h1>用训练好的模型驱动机械臂执行任务</h1>
          <p>
            选择模型并描述目标后，模型会根据相机和关节状态持续生成动作，直接控制 Follower。
            每次执行同时保存画面、状态和动作，方便事后复盘。
          </p>
        </div>
      </section>

      <section className="card evaluation-wizard">
        <div className="evaluation-step">
          <span>1</span>
          <div>
            <h2>选择模型与对应硬件</h2>
            <p>只允许使用与训练数据来源一致、且已有 Follower 校准记录的硬件配置。</p>
            <div className="training-form-grid">
              <label className="field">
                本地模型
                <select
                  value={selectedModelId}
                  onChange={(event) => {
                    const nextModelId = event.target.value;
                    setModelId(nextModelId);
                    setProfileId(
                      readyModels.find((item) => item.id === nextModelId)?.profile_id ?? "",
                    );
                  }}
                >
                  {readyModels.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name} · {item.policy_type.toUpperCase()}
                    </option>
                  ))}
                </select>
              </label>
              <label className="field">
                硬件配置
                <select
                  value={selectedProfileId}
                  onChange={(event) => setProfileId(event.target.value)}
                >
                  {profiles.data?.items.map((profile) => (
                    <option key={profile.id} value={profile.id}>{profile.name}</option>
                  ))}
                </select>
              </label>
            </div>
            <div className="schema-check-list">
              {preflight.data?.checks.map((check) => (
                <div key={check.code} className={check.passed ? "passed" : "blocked"}>
                  {check.passed ? <Check size={14} /> : <AlertTriangle size={14} />}
                  <span><strong>{check.title}</strong><small>{check.summary}</small></span>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="evaluation-step">
          <span>2</span>
          <div>
            <h2>告诉模型要执行什么</h2>
            <p>任务描述会传给推理进程；每次执行都会记录相机、关节状态和模型动作。</p>
            <div className="training-form-grid">
              <label className="field">
                推理记录标识
                <input
                  value={repoId}
                  onChange={(event) => setRepoId(event.target.value)}
                  placeholder="用户名/inference_名称"
                />
              </label>
              <label className="field field-wide">
                任务描述
                <input
                  value={task}
                  onChange={(event) => setTask(event.target.value)}
                  placeholder="例如：把红色方块放进左侧盒子"
                />
              </label>
              <label className="field">
                执行次数
                <input
                  type="number"
                  min={1}
                  max={100}
                  value={episodes}
                  onChange={(event) => setEpisodes(Number(event.target.value))}
                />
              </label>
              <label className="field">
                单次最长秒数
                <input
                  type="number"
                  min={2}
                  value={duration}
                  onChange={(event) => setDuration(Number(event.target.value))}
                />
              </label>
              <label className="field">
                场景复位秒数
                <input
                  type="number"
                  min={0}
                  value={resetDuration}
                  onChange={(event) => setResetDuration(Number(event.target.value))}
                />
              </label>
            </div>
          </div>
        </div>

        <div className="evaluation-step danger-step">
          <span>3</span>
          <div>
            <h2>确认模型运动安全</h2>
            <div className="danger-callout">
              <AlertTriangle size={19} />
              <p>
                模型输出不可预测。移除人员和易损物，把手放在舵机电源开关旁。
                网页停止不能替代物理断电。
              </p>
            </div>
            <label className={`motion-confirm${confirmed ? " confirmed" : ""}`}>
              <input
                type="checkbox"
                checked={confirmed}
                onChange={(event) => setConfirmed(event.target.checked)}
              />
              <span>{confirmed ? <Check size={17} /> : <ShieldCheck size={17} />}</span>
              <div>
                <strong>我已清空工作区并准备物理断电</strong>
                <p>创建任务后还有最后一次确认；确认前不会加载模型或连接机械臂。</p>
              </div>
            </label>
            <button
              className="button button-danger evaluation-start"
              disabled={
                !confirmed ||
                !preflight.data?.compatible ||
                !task ||
                !repoId ||
                start.isPending
              }
              onClick={() =>
                start.mutate(
                  {
                    model_id: selectedModelId,
                    profile_id: selectedProfileId,
                    repo_id: repoId,
                    task,
                    num_episodes: episodes,
                    episode_duration_s: duration,
                    reset_duration_s: resetDuration,
                  },
                  {
                    onSuccess: (job) => navigate(`/inference/session?job=${job.id}`),
                  },
                )
              }
            >
              <Play size={16} /> 创建推理任务并进入最终确认
            </button>
            {start.error && <ErrorPanel error={start.error} />}
          </div>
        </div>
      </section>

      {!readyModels.length && (
        <section className="card empty-datasets">
          <Bot size={34} />
          <h2>还没有可用于推理的模型</h2>
          <p>先完成一次训练并生成完整检查点。</p>
          <button className="button button-primary" onClick={() => navigate("/training")}>
            去训练
          </button>
        </section>
      )}
    </div>
  );
}
