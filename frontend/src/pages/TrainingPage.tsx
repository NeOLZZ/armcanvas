import {
  AlertTriangle,
  BarChart3,
  Check,
  ChevronDown,
  Cpu,
  Database,
  Gauge,
  Play,
  Save,
  Sparkles,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import type { TrainingRecipeCreate } from "../api/client";
import {
  useCreateTrainingRecipe,
  useDatasets,
  useHuggingFaceStatus,
  usePolicies,
  useStartTraining,
  useTrainingDatasetPreflight,
  useTrainingRecipes,
  useTrainingResources,
  useWandbStatus,
} from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";

export function TrainingPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const datasets = useDatasets();
  const policies = usePolicies();
  const [datasetId, setDatasetId] = useState(params.get("dataset") ?? "");
  const [policyType, setPolicyType] = useState<TrainingRecipeCreate["policy_type"]>("act");
  const [device, setDevice] = useState<"cuda" | "cpu">("cuda");
  const [name, setName] = useState("ACT 基线训练");
  const [steps, setSteps] = useState(100_000);
  const [batchSize, setBatchSize] = useState(8);
  const [saveFreq, setSaveFreq] = useState(20_000);
  const [numWorkers, setNumWorkers] = useState(4);
  const [useAmp, setUseAmp] = useState(false);
  const [wandbEnabled, setWandbEnabled] = useState(false);
  const [pushToHub, setPushToHub] = useState(false);
  const [modelRepoId, setModelRepoId] = useState("");
  const [pretrainedModel, setPretrainedModel] = useState("");
  const [peftEnabled, setPeftEnabled] = useState(false);
  const [peftRank, setPeftRank] = useState(16);
  const [advanced, setAdvanced] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const datasetPreflight = useTrainingDatasetPreflight(datasetId);
  const resources = useTrainingResources(policyType, device);
  const recipes = useTrainingRecipes(datasetId);
  const huggingFace = useHuggingFaceStatus();
  const wandb = useWandbStatus();
  const createRecipe = useCreateTrainingRecipe();
  const startTraining = useStartTraining();

  const usableDatasets = useMemo(
    () => datasets.data?.items.filter((item) => ["ready", "uploaded"].includes(item.status) && item.num_episodes > 0) ?? [],
    [datasets.data],
  );
  useEffect(() => {
    const firstDataset = usableDatasets[0];
    if (!datasetId && firstDataset) setDatasetId(firstDataset.id);
  }, [datasetId, usableDatasets]);
  const policy = policies.data?.items.find((item) => item.type === policyType);
  useEffect(() => {
    if (policy && !policy.supports_peft) setPeftEnabled(false);
  }, [policy]);
  const blocked = !datasetPreflight.data?.compatible || !resources.data?.ready || !policy?.available || (pushToHub && !huggingFace.data?.authenticated) || (wandbEnabled && !wandb.data?.authenticated) || (!policy?.supports_fresh_training && !pretrainedModel);
  const trainingError = createRecipe.error ?? startTraining.error;

  const buildRecipe = (): TrainingRecipeCreate => ({
    name,
    dataset_id: datasetId,
    policy_type: policyType,
    steps,
    batch_size: batchSize,
    save_freq: Math.min(saveFreq, steps),
    log_freq: Math.min(200, steps),
    num_workers: numWorkers,
    device,
    use_amp: useAmp,
    wandb_enabled: wandbEnabled,
    wandb_project: "armcanvas",
    push_to_hub: pushToHub,
    model_repo_id: modelRepoId || null,
    pretrained_model: pretrainedModel || null,
    peft_enabled: peftEnabled,
    peft_rank: peftRank,
  });

  const saveAndStart = async () => {
    const recipe = await createRecipe.mutateAsync(buildRecipe());
    const job = await startTraining.mutateAsync(recipe.id);
    navigate(`/training/session?job=${job.id}`);
  };

  return <div className="page-stack training-page">
    <section className="page-hero compact-hero"><div><span className="eyebrow"><BarChart3 size={15} /> Phase 5 · 模型训练</span><h1>先跑通 ACT，再按资源选择高级策略</h1><p>页面只显示当前环境真正具备的策略依赖；每次运行都会保存数据集、参数、版本、日志和检查点位置。</p></div><button className="button button-secondary" onClick={() => navigate("/models")}>查看模型</button></section>

    {datasets.isPending || policies.isPending ? <LoadingPanel message="正在读取数据与策略目录" /> : <>
      <section className="card training-step"><span className="setup-step-number">1</span><div><span className="eyebrow"><Database size={14} /> 训练数据</span><h2>选择已经质检的数据集</h2><label className="field">本地数据集<select value={datasetId} onChange={(event) => { setDatasetId(event.target.value); setConfirmed(false); }}>{usableDatasets.map((dataset) => <option value={dataset.id} key={dataset.id}>{dataset.repo_id} · {dataset.num_episodes} episodes</option>)}</select></label>{!usableDatasets.length && <div className="blocker-box"><AlertTriangle size={17} /><div><strong>还没有可训练数据</strong><p>先完成采集和质检；推荐用“派生数据集”固定训练范围。</p></div></div>}<div className="schema-check-list">{datasetPreflight.data?.checks.map((check) => <div key={check.code} className={check.passed ? "passed" : "blocked"}>{check.passed ? <Check size={14} /> : <AlertTriangle size={14} />}<span><strong>{check.title}</strong><small>{check.summary}</small></span></div>)}</div></div></section>

      <section className="card training-step"><span className="setup-step-number">2</span><div><span className="eyebrow"><Sparkles size={14} /> 策略目录</span><h2>从系统当前支持的能力中选择</h2><div className="policy-grid">{policies.data?.items.map((item) => <button key={item.type} disabled={!item.available} className={`policy-card${policyType === item.type ? " selected" : ""}`} onClick={() => { setPolicyType(item.type); setName(`${item.name} 训练`); setConfirmed(false); }}><span><strong>{item.name}</strong>{item.beginner_recommended && <em>新手推荐</em>}</span><small>{item.family} · 建议 ≥ {item.minimum_vram_gb} GiB</small><p>{item.summary}</p>{!item.available && <b>缺少：{item.missing_dependencies.join("、")}</b>}</button>)}</div>{policy && !policy.supports_fresh_training && <label className="field">预训练模型（Hugging Face repo）<input value={pretrainedModel} onChange={(event) => setPretrainedModel(event.target.value)} placeholder="组织/兼容模型" /></label>}</div></section>

      <section className="card training-step"><span className="setup-step-number">3</span><div><span className="eyebrow"><Gauge size={14} /> 计算资源与参数</span><h2>使用保守默认值开始</h2><div className="training-form-grid"><label className="field">运行名称<input value={name} onChange={(event) => setName(event.target.value)} /></label><label className="field">训练设备<select value={device} onChange={(event) => setDevice(event.target.value as "cuda" | "cpu")}><option value="cuda">NVIDIA CUDA</option><option value="cpu">CPU 体验模式</option></select></label><label className="field">训练步数<input type="number" min={10} value={steps} onChange={(event) => setSteps(Number(event.target.value))} /></label><label className="field">Batch size<input type="number" min={1} value={batchSize} onChange={(event) => setBatchSize(Number(event.target.value))} /></label></div><div className="resource-checks">{resources.data?.checks.map((check) => <div key={check.code} className={check.passed ? "passed" : "blocked"}>{check.passed ? <Check size={14} /> : <AlertTriangle size={14} />}<span><strong>{check.title}</strong><small>{check.summary}</small></span></div>)}</div><button className="advanced-toggle" onClick={() => setAdvanced((value) => !value)}><ChevronDown size={14} className={advanced ? "rotated" : ""} /> 高级参数</button>{advanced && <div className="advanced-panel"><div className="training-form-grid"><label className="field">检查点间隔<input type="number" min={10} value={saveFreq} onChange={(event) => setSaveFreq(Number(event.target.value))} /></label><label className="field">数据加载进程<input type="number" min={0} value={numWorkers} onChange={(event) => setNumWorkers(Number(event.target.value))} /></label></div><label className={`simple-check${useAmp ? " checked" : ""}`}><input type="checkbox" checked={useAmp} onChange={(event) => setUseAmp(event.target.checked)} /><span><strong>自动混合精度</strong><small>只有当前策略和设备支持时才会生效</small></span></label>{policy?.supports_peft && <><label className={`simple-check${peftEnabled ? " checked" : ""}`}><input type="checkbox" checked={peftEnabled} onChange={(event) => setPeftEnabled(event.target.checked)} /><span><strong>PEFT / LoRA</strong><small>仅训练少量适配参数，必须选择预训练模型</small></span></label>{peftEnabled && <label className="field">LoRA rank<input type="number" min={1} max={256} value={peftRank} onChange={(event) => setPeftRank(Number(event.target.value))} /></label>}</>}</div>}</div></section>

      <section className="card training-step"><span className="setup-step-number">4</span><div><span className="eyebrow"><Save size={14} /> 记录与输出</span><h2>所有外部上传都默认关闭</h2><label className={`simple-check${wandbEnabled ? " checked" : ""}`}><input type="checkbox" checked={wandbEnabled} onChange={(event) => setWandbEnabled(event.target.checked)} /><span><strong>记录到 Weights & Biases</strong><small>{wandb.data?.note ?? "正在检查本地状态"}</small></span></label><label className={`simple-check${pushToHub ? " checked" : ""}`}><input type="checkbox" checked={pushToHub} onChange={(event) => setPushToHub(event.target.checked)} /><span><strong>完成后上传 Hugging Face 模型</strong><small>{huggingFace.data?.note ?? "正在检查本地状态"}</small></span></label>{pushToHub && <label className="field">模型仓库标识<input value={modelRepoId} onChange={(event) => setModelRepoId(event.target.value)} placeholder="用户名/模型名" /></label>}<label className={`motion-confirm${confirmed ? " confirmed" : ""}`}><input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} /><span>{confirmed ? <Check size={17} /> : <Cpu size={17} />}</span><div><strong>我已确认数据范围、设备和输出位置</strong><p>训练会长时间占用所选 GPU/CPU；启动后可在训练会话页查看并安全停止。</p></div></label><button className="button button-primary training-start" disabled={!confirmed || blocked || createRecipe.isPending || startTraining.isPending || !name || (pushToHub && !modelRepoId)} onClick={() => void saveAndStart()}><Play size={16} /> 保存配方并开始训练</button>{trainingError && <ErrorPanel error={trainingError} />}</div></section>

      {recipes.data?.items.length ? <section className="card saved-training-recipes"><div className="card-heading"><div><span className="eyebrow">可复用配方</span><h2>这个数据集以前保存的训练设置</h2></div></div>{recipes.data.items.map((recipe) => <div className="saved-recipe" key={recipe.id}><span><strong>{recipe.name}</strong><small>{recipe.policy_type.toUpperCase()} · {recipe.steps.toLocaleString()} 步 · batch {recipe.batch_size}</small></span><button className="button button-secondary" disabled={startTraining.isPending} onClick={() => startTraining.mutate(recipe.id, { onSuccess: (job) => navigate(`/training/session?job=${job.id}`) })}><Play size={14} /> 再次运行</button></div>)}</section> : null}
    </>}
  </div>;
}
