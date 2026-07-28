import { AlertTriangle, ArrowRight, Box, Cloud, Database, Play, RefreshCw } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { useModels, useResumeTraining } from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";
import { formatBytes, formatTime } from "../lib/format";

const modelStatus: Record<string, string> = {
  preparing: "准备中",
  training: "训练中",
  ready: "可推理",
  interrupted: "已中断",
  failed: "失败",
  uploaded: "已上传",
};

export function ModelsPage() {
  const navigate = useNavigate();
  const models = useModels();
  const resume = useResumeTraining();

  return (
    <div className="page-stack models-page">
      <section className="page-hero compact-hero">
        <div>
          <span className="eyebrow"><Box size={15} /> Phase 5 · 模型资产</span>
          <h1>每个检查点都知道自己从哪里来</h1>
          <p>模型清单关联训练配方、数据集、硬件来源、最新指标和可复现配置。</p>
        </div>
        <button className="button button-primary" onClick={() => navigate("/training")}>
          <Play size={15} /> 新建训练
        </button>
      </section>

      {models.isPending && <LoadingPanel message="正在读取本地模型" />}
      {models.error && <ErrorPanel error={models.error} retry={() => void models.refetch()} />}

      <div className="model-grid">
        {models.data?.items.map((model) => (
          <article className="card model-card" key={model.id}>
            <header>
              <span><Box size={20} /></span>
              <div>
                <strong>{model.name}</strong>
                <small>{model.policy_type.toUpperCase()} · {model.dataset_repo_id}</small>
              </div>
              <em className={`model-status ${model.status}`}>
                {modelStatus[model.status] ?? model.status}
              </em>
            </header>
            <div className="model-metrics">
              <span>
                <small>训练 step</small>
                <strong>{Number(model.metrics.step ?? 0).toLocaleString()}</strong>
              </span>
              <span>
                <small>最近 Loss</small>
                <strong>
                  {model.metrics.loss === undefined ? "—" : Number(model.metrics.loss).toFixed(4)}
                </strong>
              </span>
              <span>
                <small>磁盘</small>
                <strong>{formatBytes(model.size_bytes)}</strong>
              </span>
            </div>
            <p className="model-path">
              <Database size={13} /><code>{model.latest_checkpoint ?? model.output_dir}</code>
            </p>
            {model.last_error && (
              <div className="dataset-error"><AlertTriangle size={14} />{model.last_error}</div>
            )}
            {model.hub_url && (
              <a className="hub-link" href={model.hub_url} target="_blank" rel="noreferrer">
                <Cloud size={14} /> Hugging Face 模型
              </a>
            )}
            <footer>
              <span>{formatTime(model.updated_at)} 更新</span>
              <div>
                <button
                  className="icon-button"
                  aria-label="刷新模型"
                  onClick={() => void models.refetch()}
                >
                  <RefreshCw size={14} />
                </button>
                {["interrupted", "failed"].includes(model.status) && model.latest_checkpoint && (
                  <button
                    className="button button-secondary"
                    disabled={resume.isPending}
                    onClick={() =>
                      resume.mutate(model.id, {
                        onSuccess: (job) => navigate(`/training/session?job=${job.id}`),
                      })
                    }
                  >
                    恢复训练
                  </button>
                )}
                {["ready", "uploaded"].includes(model.status) && (
                  <button
                    className="button button-primary"
                    onClick={() => navigate(`/inference?model=${model.id}`)}
                  >
                    开始推理 <ArrowRight size={14} />
                  </button>
                )}
              </div>
            </footer>
          </article>
        ))}
      </div>

      {!models.isPending && !models.data?.items.length && (
        <section className="card empty-datasets">
          <Box size={34} />
          <h2>还没有训练模型</h2>
          <p>从经过质检的数据集创建第一条 ACT 基线。</p>
          <button className="button button-primary" onClick={() => navigate("/training")}>
            配置第一次训练
          </button>
        </section>
      )}
      {resume.error && <ErrorPanel error={resume.error} />}
    </div>
  );
}
