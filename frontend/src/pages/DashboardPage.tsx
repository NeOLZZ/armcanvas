import {
  AlertTriangle,
  ArrowRight,
  Bot,
  Check,
  CheckCircle2,
  ChevronRight,
  Circle,
  Clock3,
  ShieldCheck,
  Sparkles,
  TerminalSquare,
} from "lucide-react";
import { useNavigate } from "react-router-dom";

import { type Job } from "../api/client";
import { useDashboard, useSystemChecks, useSystemInfo } from "../api/queries";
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

function jobDestination(job: Job): string {
  const profile = String(job.parameters.profile_id ?? "");
  const role = String(job.parameters.role ?? "");
  if (job.kind === "so101_setup_motors") return `/setup/motors/session?job=${job.id}&profile=${profile}&role=${role}`;
  if (job.kind === "so101_numeric_calibrate") return `/setup/calibration/numeric?job=${job.id}&profile=${profile}&role=${role}`;
  if (job.kind === "so101_teleoperate") return `/operate/session?job=${job.id}&profile=${profile}`;
  if (job.kind === "so101_capture") return `/capture/session?job=${job.id}`;
  if (job.kind === "so101_replay") return `/replay/session?job=${job.id}`;
  if (job.kind === "policy_training") return `/training/session?job=${job.id}`;
  if (job.kind === "policy_inference") return `/inference/session?job=${job.id}`;
  if (job.kind === "dataset_derive") return "/datasets";
  if (job.kind === "so101_calibrate") return `/setup/calibration?profile=${profile}`;
  return "/";
}

export function DashboardPage() {
  const navigate = useNavigate();
  const dashboard = useDashboard();
  const checks = useSystemChecks();
  const systemInfo = useSystemInfo();

  const checkCounts = checks.data ? countChecks(checks.data.checks) : undefined;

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
            <button className="button button-ghost" onClick={() => navigate("/setup/hardware")}>
              <Bot size={16} /> 配置真实硬件
            </button>
          </div>
          <div className={`safe-note ${systemInfo.data?.hardware_writes_enabled ? "hardware-active" : ""}`}><ShieldCheck size={16} /> {systemInfo.data?.hardware_writes_enabled ? "真实硬件能力已启用；每次动作仍需在网页单独确认" : "硬件写入已停用，请通过 ./scripts/start.sh 启动完整服务"}</div>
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
                  const route = routes[stage.key];
                  if (route) navigate(route);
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
            <div><span className="section-kicker">真实硬件入口</span><h2>连接你的 SO-101</h2></div>
            <span className="capability-badge"><ShieldCheck size={14} /> 网页安全确认</span>
          </div>
          <p>确认 SO-101 Pro 的 Leader 5V / Follower 12V 供电，再绑定两条机械臂串口。保存配置不会立即移动机械臂。</p>
          <div className="quick-features">
            <span><Bot size={16} /> 双臂端口绑定</span>
            <span><ShieldCheck size={16} /> 动作逐次确认</span>
          </div>
          <button className="button button-dark button-full" onClick={() => navigate("/setup/hardware")}>
            <Bot size={16} /> 开始配置真实硬件
          </button>
        </section>
      </div>

      <section className="card recent-section">
        <div className="card-heading">
          <div><span className="section-kicker">保持掌控</span><h2>最近运行记录</h2></div>
        </div>
        {!dashboard.data?.recent_jobs.length && (
          <div className="empty-row"><Clock3 size={20} /><span><strong>还没有运行记录</strong><small>开始初始化、校准或采集后，进度和日志会显示在这里。</small></span></div>
        )}
        <div className="recent-jobs-list">
          {dashboard.data?.recent_jobs.map((job) => (
            <RecentJob key={job.id} job={job} onOpen={() => navigate(jobDestination(job))} />
          ))}
        </div>
      </section>
    </div>
  );
}
