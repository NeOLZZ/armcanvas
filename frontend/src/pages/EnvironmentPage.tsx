import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Camera,
  Check,
  ChevronDown,
  CircleHelp,
  Cpu,
  HardDrive,
  RefreshCw,
  ShieldCheck,
  Terminal,
  Usb,
  Zap,
} from "lucide-react";
import { useNavigate } from "react-router-dom";

import type { Check as CheckType } from "../api/client";
import { useSystemChecks, useSystemInfo } from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";
import { StatusPill } from "../components/StatusPill";
import { countChecks } from "../lib/format";

const checkIcons: Record<string, typeof Cpu> = {
  "python.version": Terminal,
  "tool.git": Terminal,
  "tool.ffmpeg": Camera,
  "gpu.nvidia": Cpu,
  "python.torch": Zap,
  "storage.free_space": HardDrive,
  "lerobot.installation": ShieldCheck,
  "devices.serial_permissions": Usb,
};

function CheckCard({ check }: { check: CheckType }) {
  const Icon = checkIcons[check.code] ?? CircleHelp;
  const actions = check.suggested_actions ?? [];
  const details = check.details ?? {};
  return (
    <details className={`check-card check-${check.status}`} open={check.status !== "pass"}>
      <summary>
        <span className="check-icon"><Icon size={20} /></span>
        <span className="check-copy"><strong>{check.title}</strong><small>{check.summary}</small></span>
        <StatusPill kind="check" value={check.status} />
        <ChevronDown className="details-chevron" size={17} />
      </summary>
      {(actions.length > 0 || Object.keys(details).length > 0) && (
        <div className="check-details">
          {actions.map((action) => (
            <p className="suggestion" key={action}><ArrowRight size={14} /> {action}</p>
          ))}
          <dl>
            {Object.entries(details).slice(0, 5).map(([key, value]) => (
              <div key={key}><dt>{key}</dt><dd>{Array.isArray(value) ? value.join("、") : String(value ?? "—")}</dd></div>
            ))}
          </dl>
        </div>
      )}
    </details>
  );
}

export function EnvironmentPage() {
  const navigate = useNavigate();
  const report = useSystemChecks();
  const info = useSystemInfo();
  const counts = report.data ? countChecks(report.data.checks) : undefined;

  return (
    <div className="environment-page page-stack narrow-page">
      <button className="back-link" onClick={() => navigate("/")}><ArrowLeft size={16} /> 返回总览</button>
      <section className="page-hero compact-hero">
        <div>
          <span className="eyebrow"><ShieldCheck size={15} /> 第 1 步 · 不接触真实硬件</span>
          <h1>先确认这台电脑准备好了</h1>
          <p>我们会检查软件版本、显卡、磁盘、串口权限和摄像头节点。检查只读取系统信息，不会打开串口、相机或让机械臂运动。</p>
        </div>
        <button className="button button-secondary" onClick={() => void report.refetch()} disabled={report.isFetching}>
          <RefreshCw className={report.isFetching ? "spin" : ""} size={16} />
          {report.isFetching ? "正在重新检查" : "重新检查"}
        </button>
      </section>

      <div className="safety-banner">
        <ShieldCheck size={21} />
        <div><strong>放心检查</strong><p>本页面只读。真实硬件操作会在后续向导中单独确认电压和工作区安全。</p></div>
        <span>不会执行动作</span>
      </div>

      {report.isPending && <LoadingPanel message="正在检查 Python、GPU 与 LeRobot" />}
      {report.error && <ErrorPanel error={report.error} retry={() => void report.refetch()} />}
      {report.data && counts && (
        <>
          <section className="check-summary card">
            <div className="summary-main">
              <span className={`summary-symbol ${counts.fail ? "has-fail" : "has-warning"}`}>
                {counts.fail ? <AlertTriangle size={28} /> : <Check size={28} />}
              </span>
              <div>
                <span className="section-kicker">检查完成</span>
                <h2>{counts.fail ? "有问题需要先修复" : "基础环境已经可以使用"}</h2>
                <p>{counts.pass} 项通过，{counts.warning} 项提醒，{counts.fail} 项未通过。</p>
              </div>
            </div>
            <div className="summary-metrics">
              <div><strong>{counts.pass}</strong><span>已通过</span></div>
              <div><strong>{counts.warning}</strong><span>需留意</span></div>
              <div><strong>{counts.fail}</strong><span>阻塞</span></div>
            </div>
          </section>

          <section className="section-block">
            <div className="section-heading-row">
              <div><span className="section-kicker">软件与算力</span><h2>运行环境</h2></div>
              <span className="subtle-meta">点击每一项可查看细节</span>
            </div>
            <div className="checks-grid">
              {report.data.checks.map((check) => <CheckCard key={check.code} check={check} />)}
            </div>
          </section>

          <section className="section-block">
            <div className="section-heading-row">
              <div><span className="section-kicker">只读发现</span><h2>已连接设备</h2></div>
              <span className="subtle-meta">没有打开任何设备</span>
            </div>
            <div className="device-grid">
              <div className="device-card">
                <div className="device-card-head"><span><Usb size={20} /></span><div><strong>USB 串口</strong><small>{report.data.devices.serial.length} 个候选设备</small></div></div>
                <div className="device-list">
                  {report.data.devices.serial.length === 0 && <p className="device-empty">暂未发现 USB 串口控制板</p>}
                  {report.data.devices.serial.map((device) => (
                    <div className="device-row" key={device.path}>
                      <span><strong>{device.path}</strong><small>{device.description ?? "USB 串口设备"}</small></span>
                      <span className={device.accessible ? "access-ok" : "access-warning"}>{device.accessible ? "可读写" : "缺少权限"}</span>
                    </div>
                  ))}
                </div>
              </div>
              <div className="device-card">
                <div className="device-card-head"><span><Camera size={20} /></span><div><strong>视频节点</strong><small>{report.data.devices.cameras.length} 个节点</small></div></div>
                <div className="device-list">
                  {report.data.devices.cameras.length === 0 && <p className="device-empty">暂未发现摄像头节点</p>}
                  {report.data.devices.cameras.map((device) => (
                    <div className="device-row" key={device.path}>
                      <span><strong>{device.path}</strong><small>{device.name}{device.stable_path ? ` · 稳定路径 ${device.stable_path}` : ""}</small></span>
                      <span className={device.accessible ? "access-ok" : "access-warning"}>{device.accessible ? "权限正常" : "不可访问"}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </section>

          <section className="next-step-card">
            <div><span className="step-complete"><Check size={18} /></span><div><strong>环境体检已记录</strong><p>下一步选择套件版本，核对供电并绑定 Leader/Follower。</p></div></div>
            <button className="button button-primary" onClick={() => navigate("/setup/hardware")}>下一步：硬件设置 <ArrowRight size={16} /></button>
          </section>
        </>
      )}

      {info.data && <p className="technical-footnote">ArmCanvas {info.data.app_version} · API {info.data.api_version} · 数据保存在项目独立目录</p>}
    </div>
  );
}
