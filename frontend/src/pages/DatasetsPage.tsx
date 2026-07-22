import { AlertTriangle, ArrowRight, Cloud, Database, Eye, FolderOpen, HardDrive, RefreshCw } from "lucide-react";
import { useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { useDatasets } from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";
import { formatBytes, formatTime } from "../lib/format";

const statusLabels: Record<string, string> = {
  preparing: "准备中",
  recording: "采集中",
  finalizing: "写入中",
  ready: "本地可用",
  interrupted: "可检查后恢复",
  failed: "失败",
  uploading: "上传中",
  uploaded: "已上传",
};

export function DatasetsPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const datasets = useDatasets();
  const highlighted = params.get("dataset");

  useEffect(() => {
    if (!highlighted) return;
    document.getElementById(`dataset-${highlighted}`)?.scrollIntoView({ block: "center" });
  }, [highlighted, datasets.data]);

  return <div className="page-stack datasets-page">
    <section className="page-hero compact-hero"><div><span className="eyebrow"><Database size={15} /> Phase 4 · 数据工作台</span><h1>先质检，再把可信数据交给训练</h1><p>原始数据保持不动。逐段同步查看视频和关节曲线，标记质量后可生成带来源记录的派生数据集。</p></div><button className="button button-primary" onClick={() => navigate("/capture")}><ArrowRight size={16} /> 新建采集</button></section>
    {datasets.isPending && <LoadingPanel message="正在读取本地数据清单" />}
    {datasets.error && <ErrorPanel error={datasets.error} retry={() => void datasets.refetch()} />}
    {!datasets.isPending && !datasets.data?.items.length && <section className="card empty-datasets"><Database size={34} /><h2>还没有本地数据集</h2><p>完成第一次采集后，这里会显示路径、大小和可恢复状态。</p><button className="button button-primary" onClick={() => navigate("/capture")}>开始第一次采集</button></section>}
    <div className="dataset-grid">{datasets.data?.items.map((dataset) => {
      const canResume = ["ready", "interrupted", "failed", "uploaded"].includes(dataset.status) && dataset.num_episodes > 0;
      return <article id={`dataset-${dataset.id}`} className={`card dataset-card${highlighted === dataset.id ? " highlighted" : ""}`} key={dataset.id}>
        <div className="dataset-card-head"><span><FolderOpen size={20} /></span><div><strong>{dataset.repo_id}</strong><small>{dataset.task}</small></div><em className={`dataset-status status-${dataset.status}`}>{statusLabels[dataset.status] ?? dataset.status}</em></div>
        <div className="dataset-metrics"><span><small>episode</small><strong>{dataset.num_episodes}</strong></span><span><small>帧</small><strong>{dataset.num_frames}</strong></span><span><small>磁盘占用</small><strong>{formatBytes(dataset.size_bytes)}</strong></span></div>
        <p className="dataset-session-summary">最近一次：保存 {dataset.last_session_saved_episodes} / 计划 {dataset.last_session_planned_episodes} 段</p>
        <div className="dataset-path"><HardDrive size={14} /><code>{dataset.root}</code></div>
        {dataset.last_error && <div className="dataset-error"><AlertTriangle size={14} /><span>{dataset.last_error}</span></div>}
        {dataset.hub_url && <a className="hub-link" href={dataset.hub_url} target="_blank" rel="noreferrer"><Cloud size={14} /> 打开 Hugging Face 数据集</a>}
        {dataset.source_dataset_id && <p className="dataset-provenance">派生自数据集 {dataset.source_dataset_id.slice(0, 8)}…，筛选记录已保存</p>}
        <footer><span>{formatTime(dataset.updated_at)} 更新</span><div><button className="icon-button" onClick={() => void datasets.refetch()} aria-label="刷新数据清单"><RefreshCw size={15} /></button>{dataset.num_episodes > 0 && <button className="button button-primary" onClick={() => navigate(`/datasets/${dataset.id}/review`)}><Eye size={14} /> 质检与回放</button>}{canResume && <button className="button button-secondary" onClick={() => navigate(`/capture?mode=resume&dataset=${dataset.id}&profile=${dataset.profile_id}`)}>恢复并追加 <ArrowRight size={14} /></button>}</div></footer>
      </article>;
    })}</div>
  </div>;
}
