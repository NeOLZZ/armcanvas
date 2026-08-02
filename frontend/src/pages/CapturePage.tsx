import {
  AlertTriangle,
  ArrowRight,
  Camera,
  Check,
  CircleGauge,
  Cloud,
  Database,
  Eye,
  EyeOff,
  HardDrive,
  Play,
  Save,
  ShieldAlert,
} from "lucide-react";
import { useMemo, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { cameraPreviewUrl } from "../api/client";
import {
  useCameraConfigs,
  useCaptureEstimate,
  useCaptureRecipes,
  useCreateCaptureRecipe,
  useDatasets,
  useHardwarePreflight,
  useHardwareProfiles,
  useHardwareProgress,
  useHuggingFaceStatus,
  useStartCapture,
} from "../api/queries";
import { ErrorPanel } from "../components/Feedback";
import { formatBytes } from "../lib/format";

export function CapturePage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const profiles = useHardwareProfiles();
  const [profileChoice, setProfileChoice] = useState(params.get("profile") ?? "");
  const profileId = profileChoice || profiles.data?.items[0]?.id || "";
  const cameras = useCameraConfigs(profileId);
  const progress = useHardwareProgress(profileId);
  const preflight = useHardwarePreflight(profileId);
  const recipes = useCaptureRecipes(profileId);
  const datasets = useDatasets();
  const hub = useHuggingFaceStatus();
  const createRecipe = useCreateCaptureRecipe();
  const startCapture = useStartCapture();
  const [recipeChoice, setRecipeChoice] = useState("");
  const selectedRecipeId = recipeChoice || recipes.data?.items[0]?.id || "";
  const [cameraIds, setCameraIds] = useState<string[]>([]);
  const [previewId, setPreviewId] = useState<string>();
  const [name, setName] = useState("抓取方块入门采集");
  const [repoId, setRepoId] = useState("用户名/so101-pick-cube");
  const [task, setTask] = useState("抓起桌面上的方块并放入盒子");
  const [episodeCount, setEpisodeCount] = useState(5);
  const [episodeDuration, setEpisodeDuration] = useState(30);
  const [resetDuration, setResetDuration] = useState(10);
  const [fps, setFps] = useState<15 | 20 | 30 | 60>(30);
  const [pushToHub, setPushToHub] = useState(false);
  const [mode, setMode] = useState<"new" | "resume">(
    params.get("mode") === "resume" ? "resume" : "new",
  );
  const [resumeDatasetId, setResumeDatasetId] = useState(params.get("dataset") ?? "");
  const [confirmed, setConfirmed] = useState(false);

  const selectedRecipe = recipes.data?.items.find((item) => item.id === selectedRecipeId);
  const selectedProfile = profiles.data?.items.find((item) => item.id === profileId);
  const equivalentProfileIds = useMemo(
    () => selectedProfile?.equivalent_profile_ids ?? (profileId ? [profileId] : []),
    [profileId, selectedProfile?.equivalent_profile_ids],
  );
  const estimate = useCaptureEstimate(selectedRecipeId);
  const calibration = progress.data?.checkpoints.filter((item) => item.operation === "calibrate") ?? [];
  const calibrated = calibration.length === 2 && calibration.every((item) => item.completed);
  const compatibleDatasets = useMemo(
    () =>
      (datasets.data?.items ?? []).filter(
        (item) =>
          equivalentProfileIds.includes(item.profile_id) &&
          (!selectedRecipe || item.repo_id === selectedRecipe.repo_id) &&
          !["preparing", "recording", "finalizing", "uploading"].includes(item.status),
      ),
    [datasets.data, equivalentProfileIds, selectedRecipe],
  );
  const uploadReady = !selectedRecipe?.push_to_hub || hub.data?.authenticated;
  const canStart = Boolean(
    selectedRecipe &&
      confirmed &&
      calibrated &&
      preflight.data?.ready &&
      preflight.data.hardware_writes_enabled &&
      estimate.data?.enough_space &&
      uploadReady &&
      !previewId &&
      (mode === "new" || resumeDatasetId),
  );

  const saveRecipe = (event: FormEvent) => {
    event.preventDefault();
    if (!profileId) return;
    createRecipe.mutate(
      {
        name,
        profile_id: profileId,
        repo_id: repoId,
        task,
        episode_count: episodeCount,
        episode_duration_s: episodeDuration,
        reset_duration_s: resetDuration,
        fps,
        camera_ids: cameraIds,
        push_to_hub: pushToHub,
        hub_private: true,
      },
      { onSuccess: (recipe) => setRecipeChoice(recipe.id) },
    );
  };

  const begin = () => {
    if (!selectedRecipeId) return;
    startCapture.mutate(
      {
        recipeId: selectedRecipeId,
        mode,
        datasetId: mode === "resume" ? resumeDatasetId : undefined,
      },
      { onSuccess: (job) => navigate(`/capture/session?job=${job.id}`) },
    );
  };

  return (
    <div className="page-stack narrow-page capture-page">
      <section className="page-hero compact-hero">
        <div>
          <span className="eyebrow"><Camera size={15} /> Phase 3 · 数据采集</span>
          <h1>把一次示范，录成可训练的数据</h1>
          <p>按“选设备 → 写清任务 → 核对容量 → 开始采集”的顺序操作。每次恢复采集都会明确显示本次新增数量。</p>
        </div>
        <button className="button button-secondary" onClick={() => navigate("/datasets")}>
          <Database size={16} /> 本地数据集
        </button>
      </section>

      {!profiles.isPending && !profiles.data?.items.length && (
        <div className="blocker-box"><AlertTriangle size={18} /><div><strong>还没有硬件配置</strong><p>请先完成双臂设置、校准和相机配置。</p></div></div>
      )}
      {profiles.error && <ErrorPanel error={profiles.error} retry={() => void profiles.refetch()} />}

      <section className="card capture-step">
        <span className="setup-step-number">1</span>
        <div>
          <span className="section-kicker">录制来源</span>
          <h2>选择双臂和相机</h2>
          <label className="field">
            <span>硬件配置</span>
            <select value={profileId} onChange={(event) => { setProfileChoice(event.target.value); setCameraIds([]); setRecipeChoice(""); setPreviewId(undefined); setConfirmed(false); }}>
              <option value="">请选择</option>
              {profiles.data?.items.map((profile) => <option key={profile.id} value={profile.id}>{profile.name}</option>)}
            </select>
          </label>
          <div className="camera-choice-grid">
            {cameras.data?.items.map((camera) => {
              const checked = cameraIds.includes(camera.id);
              return <div className={`camera-choice${checked ? " selected" : ""}`} key={camera.id}>
                <label><input type="checkbox" checked={checked} onChange={() => setCameraIds((current) => checked ? current.filter((id) => id !== camera.id) : [...current, camera.id])} /><span><Check size={13} /></span><div><strong>{camera.name}</strong><small>{camera.backend} · {camera.width}×{camera.height} · {camera.fps} FPS · {camera.use_depth ? "彩色 + 深度" : "彩色"} · {camera.path}</small></div></label>
                <button className="text-button" type="button" onClick={() => setPreviewId(previewId === camera.id ? undefined : camera.id)}>{previewId === camera.id ? <EyeOff size={14} /> : <Eye size={14} />}{previewId === camera.id ? "关闭录前预览" : "录前预览"}</button>
                {previewId === camera.id && <div className="camera-preview"><img src={cameraPreviewUrl(camera.id)} alt={`${camera.name} 录前预览`} /></div>}
              </div>;
            })}
          </div>
          {!cameras.isPending && !cameras.data?.items.length && <div className="blocker-box"><Camera size={18} /><div><strong>还没有已保存的相机</strong><p>前往“相机设置”完成取帧验证并保存。</p></div></div>}
        </div>
      </section>

      <form className="card capture-step" onSubmit={saveRecipe}>
        <span className="setup-step-number">2</span>
        <div>
          <span className="section-kicker">可复用配方</span>
          <h2>告诉系统要录什么</h2>
          <div className="capture-form-grid">
            <label className="field"><span>配方名称</span><input value={name} onChange={(event) => setName(event.target.value)} required /></label>
            <label className="field"><span>数据集标识</span><input value={repoId} onChange={(event) => setRepoId(event.target.value)} pattern="[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*" required /></label>
            <label className="field field-wide"><span>单一任务描述</span><textarea value={task} onChange={(event) => setTask(event.target.value)} rows={3} required /></label>
            <label className="field"><span>本次 episode 数</span><input type="number" min={1} max={1000} value={episodeCount} onChange={(event) => setEpisodeCount(Number(event.target.value))} /></label>
            <label className="field"><span>每段录制秒数</span><input type="number" min={2} max={3600} value={episodeDuration} onChange={(event) => setEpisodeDuration(Number(event.target.value))} /></label>
            <label className="field"><span>复位参考秒数</span><input type="number" min={0} max={600} value={resetDuration} onChange={(event) => setResetDuration(Number(event.target.value))} /><small>每段结束后仍由你按空格开始下一段，不会自动开录。</small></label>
            <label className="field"><span>采集帧率</span><select value={fps} onChange={(event) => setFps(Number(event.target.value) as 15 | 20 | 30 | 60)}><option value={15}>15 FPS</option><option value={20}>20 FPS</option><option value={30}>30 FPS</option><option value={60}>60 FPS</option></select></label>
          </div>
          <label className={`simple-check ${pushToHub ? "checked" : ""}`}><input type="checkbox" checked={pushToHub} onChange={(event) => setPushToHub(event.target.checked)} /><Cloud size={17} /><span><strong>采集完成后上传 Hugging Face</strong><small>默认关闭；开启后使用本机凭据并创建私有数据集。</small></span></label>
          {pushToHub && <div className={`hub-state ${hub.data?.authenticated ? "ready" : "warning"}`}><Cloud size={15} /><span>{hub.data?.note ?? "正在检查本机登录状态…"}</span></div>}
          {createRecipe.error && <ErrorPanel error={createRecipe.error} />}
          <button className="button button-primary" disabled={!profileId || !cameraIds.length || createRecipe.isPending} type="submit"><Save size={16} /> {createRecipe.isPending ? "正在保存…" : "保存采集配方"}</button>
        </div>
      </form>

      <section className="card capture-step">
        <span className="setup-step-number">3</span>
        <div>
          <span className="section-kicker">启动前确认</span>
          <h2>选择配方和写入方式</h2>
          <label className="field"><span>已保存配方</span><select value={selectedRecipeId} onChange={(event) => { setRecipeChoice(event.target.value); setConfirmed(false); }}><option value="">请选择</option>{recipes.data?.items.map((recipe) => <option key={recipe.id} value={recipe.id}>{recipe.name} · 本次新增 {recipe.episode_count} 段</option>)}</select></label>
          <div className="capture-mode-grid">
            <label className={mode === "new" ? "selected" : ""}><input type="radio" checked={mode === "new"} onChange={() => setMode("new")} /><Database size={18} /><span><strong>新建数据集</strong><small>从 episode 0 开始。</small></span></label>
            <label className={mode === "resume" ? "selected" : ""}><input type="radio" checked={mode === "resume"} onChange={() => setMode("resume")} /><ArrowRight size={18} /><span><strong>恢复并追加</strong><small>保留原数据，本次再新增配方中的数量。</small></span></label>
          </div>
          {mode === "resume" && <label className="field"><span>恢复目标</span><select value={resumeDatasetId} onChange={(event) => setResumeDatasetId(event.target.value)}><option value="">请选择可恢复数据集</option>{compatibleDatasets.map((dataset) => <option key={dataset.id} value={dataset.id}>{dataset.repo_id} · 已有 {dataset.num_episodes} 段</option>)}</select></label>}
          <div className="estimate-grid">
            <div><CircleGauge size={19} /><span><small>本次新增</small><strong>{selectedRecipe?.episode_count ?? "—"} 段</strong></span></div>
            <div><HardDrive size={19} /><span><small>预计占用</small><strong>{formatBytes(estimate.data?.estimated_bytes)}</strong></span></div>
            <div><Database size={19} /><span><small>磁盘可用</small><strong>{formatBytes(estimate.data?.available_bytes)}</strong></span></div>
          </div>
          {estimate.data && <p className="estimate-note">{estimate.data.basis}。这只是规划值，实际编码大小可能不同。</p>}
          {previewId && <div className="blocker-box"><EyeOff size={18} /><div><strong>请先关闭录前预览</strong><p>正式采集需要独占相机，关闭预览后才可启动。</p></div></div>}
          {!calibrated && profileId && <div className="blocker-box"><AlertTriangle size={18} /><div><strong>双臂校准还未完成</strong><p>Leader 和 Follower 都需要有成功校准记录。</p></div></div>}
          {preflight.data && (!preflight.data.ready || !preflight.data.hardware_writes_enabled) && <div className="blocker-box"><ShieldAlert size={18} /><div><strong>真实硬件前置检查未通过</strong>{preflight.data.blockers.map((item) => <p key={item}>{item}</p>)}{preflight.data.warnings.map((item) => <p key={item}>{item}</p>)}</div></div>}
          <label className={`motion-confirm ${confirmed ? "confirmed" : ""}`}><input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} /><span><ShieldAlert size={20} /></span><div><strong>我已核对工作区、供电、机械臂和相机</strong><p>本次启动会让 Follower 真实运动；异常时立即物理断电。</p></div></label>
          {startCapture.error && <ErrorPanel error={startCapture.error} />}
          <button className="button button-danger capture-start" disabled={!canStart || startCapture.isPending} onClick={begin}><Play size={17} /> {startCapture.isPending ? "正在准备设备…" : mode === "resume" ? "恢复并追加采集" : "开始新数据集采集"}</button>
        </div>
      </section>
    </div>
  );
}
