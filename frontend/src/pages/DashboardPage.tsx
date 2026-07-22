import {
  AlertTriangle,
  ArrowRight,
  Check,
  CheckCircle2,
  ChevronRight,
  Circle,
  Clock3,
  Cpu,
  FlaskConical,
  Play,
  ShieldCheck,
  Sparkles,
  TerminalSquare,
} from "lucide-react";
import { useNavigate } from "react-router-dom";

import { type Job } from "../api/client";
import { useCreateMockJob, useDashboard, useSystemChecks } from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";
import { RobotIllustration } from "../components/RobotIllustration";
import { StatusPill } from "../components/StatusPill";
import { countChecks, formatTime } from "../lib/format";

function RecentJob({ job, onOpen }: { job: Job; onOpen: () => void }) {
  return (
    <button className="recent-job" onClick={onOpen}>
      <span className="recent-job-icon"><TerminalSquare size={18} /></span>
      <span className="recent-job-copy">
        <strong>{job.title}</strong>
        <small>{job.message} · {formatTime(job.created_at)}</small>
      </span>
      <StatusPill kind="job" value={job.state} />
      <ChevronRight size={17} />
    </button>
  );
}

export function DashboardPage() {
  const navigate = useNavigate();
  const dashboard = useDashboard();
  const checks = useSystemChecks();
  const createMock = useCreateMockJob();

  const checkCounts = checks.data ? countChecks(checks.data.checks) : undefined;
  const runMock = () => {
    createMock.mutate(undefined, {
      onSuccess: (job) => navigate(`/tasks?job=${job.id}`),
    });
  };

  return (
    <div className="dashboard-page page-stack">
      <section className="welcome-card">
        <div className="welcome-copy">
          <span className="eyebrow"><Sparkles size={15} /> 你好，欢迎来到 ArmCanvas</span>
          <h1>从这里开始，<br />一步步学会你的机械臂</h1>
          <p>先确认电脑环境，再连接和校准硬件。每一步都会告诉你为什么做、检测到了什么，以及怎样算完成。</p>
          <div className="welcome-actions">
            <button className="button button-primary" onClick={() => navigate("/setup/environment")}>
              开始环境体检 <ArrowRight size={17} />
            </button>
            <button className="button button-ghost" onClick={runMock} disabled={createMock.isPending}>
              <Play size={16} fill="currentColor" />
              {createMock.isPending ? "正在创建…" : "启动安全演示"}
            </button>
          </div>
          <div className={`safe-note ${dashboard.data?.safe_mode === false ? "hardware-active" : ""}`}><ShieldCheck size={16} /> {dashboard.data?.safe_mode === false ? "真实硬件模式已启用；每次动作仍需单独确认" : "当前为只读 / Mock 模式，不会移动真实机械臂"}</div>
        </div>
        <RobotIllustration />
      </section>

      <section className="section-block">
        <div className="section-heading-row">
          <div>
            <span className="section-kicker">新手路线</span>
            <h2>你的学习进度</h2>
          </div>
          <span className="phase-label">Phase 6 · 发布加固</span>
        </div>
        {dashboard.isPending && <LoadingPanel message="正在准备学习路线" />}
        {dashboard.error && <ErrorPanel error={dashboard.error} retry={() => void dashboard.refetch()} />}
        {dashboard.data && (
          <div className="learning-path">
            {dashboard.data.stages.map((stage, index) => (
              <button
                className={`path-step ${stage.status}`}
                key={stage.key}
                disabled={stage.status === "locked"}
                onClick={() => {
                  const routes: Record<string, string> = {
                    environment: "/setup/environment",
                    hardware: "/setup/hardware",
                    calibration: "/setup/calibration",
                    capture: "/capture",
                    review: "/datasets",
                    training: "/training",
                    diagnostics: "/settings",
                  };
                  if (routes[stage.key]) navigate(routes[stage.key]);
                }}
              >
                <span className="path-number">
                  {stage.status === "current" ? <Circle size={9} fill="currentColor" /> : index + 1}
                </span>
                <span className="path-copy">
                  <small>{stage.status === "current" ? "现在开始" : stage.status === "available" ? "可以继续" : "后续步骤"}</small>
                  <strong>{stage.title}</strong>
                  <span>{stage.description}</span>
                </span>
                {stage.status !== "locked" ? <ArrowRight size={18} /> : <span className="lock-text">未开放</span>}
              </button>
            ))}
          </div>
        )}
      </section>

      <div className="dashboard-grid">
        <section className="card readiness-card">
          <div className="card-heading">
            <div><span className="section-kicker">实时诊断</span><h2>环境准备情况</h2></div>
            <button className="text-button" onClick={() => navigate("/setup/environment")}>查看全部 <ArrowRight size={15} /></button>
          </div>
          {checks.isPending && <div className="inline-loading"><span className="mini-spinner" /> 正在体检这台电脑…</div>}
          {checks.error && <ErrorPanel error={checks.error} retry={() => void checks.refetch()} />}
          {checks.data && checkCounts && (
            <>
              <div className="readiness-score">
                <div className="score-ring" style={{ "--score": `${Math.round((checkCounts.pass / checks.data.checks.length) * 100)}%` } as React.CSSProperties}>
                  <span><strong>{checkCounts.pass}</strong><small>项通过</small></span>
                </div>
                <div className="score-copy">
                  <strong>{checkCounts.fail ? "存在阻塞问题" : checkCounts.warning ? "基础环境已就绪" : "全部准备完成"}</strong>
                  <p>{checkCounts.warning ? `还有 ${checkCounts.warning} 项需要在连接硬件前处理。` : "可以继续下一步。"}</p>
                  <div className="score-legend">
                    <span className="legend-pass"><Check size={13} /> {checkCounts.pass} 通过</span>
                    <span className="legend-warning"><AlertTriangle size={13} /> {checkCounts.warning} 提醒</span>
                  </div>
                </div>
              </div>
              <div className="environment-highlights">
                {checks.data.checks.slice(0, 4).map((check) => (
                  <div key={check.code}><CheckCircle2 size={16} /><span><small>{check.title}</small><strong>{check.summary}</strong></span></div>
                ))}
              </div>
            </>
          )}
        </section>

        <section className="card quick-start-card">
          <div className="card-heading">
            <div><span className="section-kicker">无硬件也能体验</span><h2>Mock Robot 演示</h2></div>
            <span className="mock-badge"><FlaskConical size={14} /> 安全</span>
          </div>
          <p>用模拟 SO-101 走完校准、遥操作、采集、训练和评估，提前了解完整流程。</p>
          <div className="mock-features">
            <span><Clock3 size={16} /> 约 6 秒</span>
            <span><Cpu size={16} /> 不占用硬件</span>
          </div>
          {createMock.error && <p className="inline-error">{createMock.error.message}</p>}
          <button className="button button-dark button-full" onClick={runMock} disabled={createMock.isPending}>
            <Play size={16} fill="currentColor" /> {createMock.isPending ? "正在启动…" : "启动安全演示"}
          </button>
        </section>
      </div>

      <section className="card recent-section">
        <div className="card-heading">
          <div><span className="section-kicker">保持掌控</span><h2>最近任务</h2></div>
          <button className="text-button" onClick={() => navigate("/tasks")}>任务中心 <ArrowRight size={15} /></button>
        </div>
        {!dashboard.data?.recent_jobs.length && (
          <div className="empty-row"><Clock3 size={20} /><span><strong>还没有运行记录</strong><small>启动一次 Mock 演示后，进度和日志会显示在这里。</small></span></div>
        )}
        <div className="recent-jobs-list">
          {dashboard.data?.recent_jobs.map((job) => (
            <RecentJob key={job.id} job={job} onOpen={() => navigate(job.kind === "so101_capture" ? `/capture/session?job=${job.id}` : job.kind === "policy_training" ? `/training/session?job=${job.id}` : job.kind === "policy_evaluation" ? `/evaluation/session?job=${job.id}` : `/tasks?job=${job.id}`)} />
          ))}
        </div>
      </section>
    </div>
  );
}
