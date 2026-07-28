import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Download,
  HardDrive,
  RefreshCw,
  ShieldCheck,
  Usb,
  Wrench,
} from "lucide-react";

import { diagnosticBundleUrl } from "../api/client";
import {
  useCompatibility,
  useCreateDiagnosticBundle,
  useHuggingFaceStatus,
  usePlatformDiagnostics,
  useSystemInfo,
  useUsbDiagnostics,
  useWandbStatus,
} from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";

function supportLabel(level: "supported_x86_64" | "documented_unverified" | "unsupported") {
  if (level === "documented_unverified") return "已有指南，等待实机验收";
  if (level === "supported_x86_64") return "Ubuntu x86_64 首发支持";
  return "当前不支持真实硬件";
}

export function SettingsPage() {
  const info = useSystemInfo();
  const platform = usePlatformDiagnostics();
  const compatibility = useCompatibility();
  const usb = useUsbDiagnostics();
  const hub = useHuggingFaceStatus();
  const wandb = useWandbStatus();
  const bundle = useCreateDiagnosticBundle();
  const diagnosticsError = platform.error ?? usb.error;

  return (
    <div className="page-stack narrow-page settings-page">
      <section className="page-hero compact-hero">
        <div>
          <span className="eyebrow"><Wrench size={15} /> Phase 6 · 设置与支持</span>
          <h1>平台、存储和 USB 风险集中检查</h1>
          <p>这里不保存 Hub/W&amp;B Token，也不会自动修改内核参数。诊断包经过脱敏，分享前仍应由你再次检查。</p>
        </div>
        <button
          className="button button-secondary"
          onClick={() => { void platform.refetch(); void usb.refetch(); }}
        >
          <RefreshCw size={15} /> 重新诊断
        </button>
      </section>

      {(platform.isPending || usb.isPending) && <LoadingPanel message="正在读取平台和 USB 拓扑" />}
      {diagnosticsError && <ErrorPanel error={diagnosticsError} />}

      {platform.data && (
        <section className="card settings-card">
          <div className="card-heading">
            <div><span className="section-kicker">运行平台</span><h2><Cpu size={18} /> {platform.data.distribution}</h2></div>
            <span className={`model-status ${platform.data.blockers.length ? "failed" : "ready"}`}>
              {platform.data.is_jetson ? "Jetson" : platform.data.architecture}
            </span>
          </div>
          <div className="settings-facts">
            <span><small>系统</small><strong>{platform.data.system} · {platform.data.kernel}</strong></span>
            <span><small>支持级别</small><strong>{supportLabel(platform.data.support_level)}</strong></span>
            <span><small>设备型号</small><strong>{platform.data.device_model ?? "通用 PC"}</strong></span>
          </div>
          {[...platform.data.blockers, ...platform.data.warnings].map((warning) => (
            <div className="settings-warning" key={warning}><AlertTriangle size={15} /><span>{warning}</span></div>
          ))}
        </section>
      )}

      {usb.data && (
        <section className="card settings-card">
          <div className="card-heading">
            <div><span className="section-kicker">相机链路</span><h2><Usb size={18} /> USB 带宽与 USBFS</h2></div>
            <strong>{usb.data.estimated_total_mbps.toFixed(1)} Mbps</strong>
          </div>
          <div className="settings-facts">
            <span><small>USBFS 内存</small><strong>{usb.data.usbfs_memory_mb == null ? "无法读取" : `${usb.data.usbfs_memory_mb} MB`}</strong></span>
            <span><small>建议值</small><strong>≥ {usb.data.recommended_usbfs_memory_mb} MB</strong></span>
            <span><small>已配置相机</small><strong>{usb.data.configured_cameras.length} 台</strong></span>
          </div>
          {usb.data.configured_cameras.map((camera) => (
            <div className="usb-camera-row" key={camera.id ?? camera.name}>
              <span>{camera.name} · {camera.backend}</span><strong>约 {camera.estimated_mbps} Mbps</strong>
            </div>
          ))}
          {usb.data.warnings.map((warning) => (
            <div className="settings-warning" key={warning}><AlertTriangle size={15} /><span>{warning}</span></div>
          ))}
          <details><summary>查看 USB 拓扑</summary><pre>{usb.data.topology ?? "系统未安装 lsusb，无法显示拓扑。"}</pre></details>
          <p className="technical-note">{usb.data.estimate_note}</p>
        </section>
      )}

      <section className="settings-grid">
        <div className="card settings-card">
          <div className="card-heading"><div><span className="section-kicker">隔离存储</span><h2><HardDrive size={18} /> ArmCanvas 目录</h2></div></div>
          <dl className="path-list">
            <div><dt>数据</dt><dd>{info.data?.paths.data}</dd></div>
            <div><dt>缓存</dt><dd>{info.data?.paths.cache}</dd></div>
            <div><dt>配置</dt><dd>{info.data?.paths.config}</dd></div>
          </dl>
        </div>
        <div className="card settings-card">
          <div className="card-heading"><div><span className="section-kicker">外部服务</span><h2><ShieldCheck size={18} /> 本地凭据状态</h2></div></div>
          <div className="integration-row">
            {hub.data?.authenticated ? <CheckCircle2 size={16} /> : <AlertTriangle size={16} />}
            <span><strong>Hugging Face</strong><small>{hub.data?.note ?? "正在检查"}</small></span>
          </div>
          <div className="integration-row">
            {wandb.data?.authenticated ? <CheckCircle2 size={16} /> : <AlertTriangle size={16} />}
            <span><strong>Weights &amp; Biases</strong><small>{wandb.data?.note ?? "正在检查"}</small></span>
          </div>
        </div>
      </section>

      <section className="card settings-card">
        <div className="card-heading">
          <div><span className="section-kicker">兼容与网络</span><h2><ShieldCheck size={18} /> 本地服务边界</h2></div>
          <span className={`model-status ${info.data?.network.local_only ? "ready" : "failed"}`}>
            {info.data?.network.local_only ? "仅本机" : "局域网监听"}
          </span>
        </div>
        <div className="settings-facts">
          <span><small>监听地址</small><strong>{info.data?.network.bind_host ?? "—"}</strong></span>
          <span><small>身份认证</small><strong>{info.data?.network.authentication_enabled ? "已启用" : "未启用，不可暴露公网"}</strong></span>
          <span><small>LeRobot</small><strong>{compatibility.data?.supported_lerobot ?? "正在探测"}</strong></span>
        </div>
        {info.data && !info.data.network.local_only && (
          <div className="settings-warning"><AlertTriangle size={15} /><span>后端正在非回环地址监听。当前版本没有多用户认证，只应在可信实验室局域网使用并配置防火墙。</span></div>
        )}
        <details><summary>允许的前端来源</summary><pre>{info.data?.network.allowed_origins.join("\n") ?? "—"}</pre></details>
      </section>

      <section className="card diagnostic-card">
        <div><span className="section-kicker">获取帮助</span><h2>生成脱敏诊断包</h2><p>包含环境、平台、USB、任务摘要和最近日志尾部；不会包含 SQLite 数据库、数据集、模型或已知密钥字段。</p></div>
        <button className="button button-primary" disabled={bundle.isPending} onClick={() => bundle.mutate()}>
          <Download size={16} /> {bundle.isPending ? "正在生成…" : "生成诊断包"}
        </button>
        {bundle.data && <a className="button button-secondary" href={diagnosticBundleUrl(bundle.data.download_url)}><Download size={15} /> 下载 {Math.ceil(bundle.data.size_bytes / 1024)} KiB</a>}
        {bundle.error && <ErrorPanel error={bundle.error} />}
      </section>
    </div>
  );
}
