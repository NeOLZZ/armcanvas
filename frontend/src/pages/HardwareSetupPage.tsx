import { AlertTriangle, ArrowRight, Check, Cpu, RefreshCw, ShieldCheck, Usb, Zap } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import { useCreateHardwareProfile, useSerialDiscovery } from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";

type ArmRole = "leader" | "follower";
type Identification = {
  role: ArmRole;
  phase: "unplug" | "reconnect";
  baseline: Array<{ path: string; serialNumber?: string | null }>;
  found?: string;
  foundSerial?: string | null;
  message: string;
};

export function HardwareSetupPage() {
  const navigate = useNavigate();
  const serial = useSerialDiscovery();
  const create = useCreateHardwareProfile();
  const [name, setName] = useState("我的 SO-101");
  const [kitVariant, setKitVariant] = useState<"standard" | "pro">("standard");
  const [leaderPort, setLeaderPort] = useState("");
  const [followerPort, setFollowerPort] = useState("");
  const [safety, setSafety] = useState<Record<string, boolean>>({});
  const [identification, setIdentification] = useState<Identification>();
  const followerVoltage = kitVariant === "standard" ? 5 : 12;
  const safetyItems = [
    ["workspace_clear", "机械臂四周没有人、线缆或易碎物品"],
    ["power_wiring_checked", "接线时已断电，电源正负极和控制板方向已复核"],
    ["voltage_checked", `Leader 使用 5V，Follower 使用 ${followerVoltage}V，电源没有接反`],
    ["emergency_stop_ready", "电源开关或插头在手边，异常时可以立即物理断电"],
  ] as const;
  const allSafe = safetyItems.every(([key]) => safety[key]);
  const ports = serial.data?.items ?? [];
  const canSave = !identification && allSafe && name.trim() !== "" && leaderPort !== "" && followerPort !== "" && leaderPort !== followerPort;
  const stableSerialFor = (path: string) => {
    const serialNumber = ports.find((port) => port.path === path)?.serial_number;
    return serialNumber && ports.filter((port) => port.serial_number === serialNumber).length === 1
      ? serialNumber
      : null;
  };

  const blockers = useMemo(() => {
    const items: string[] = [];
    if (serial.data && !serial.data.current_user_has_permission) items.push("当前用户不在 dialout 组");
    if (ports.length < 2) items.push("需要同时连接 Leader 和 Follower 两块控制板");
    if (ports.some((port) => !port.accessible)) items.push("存在不可读写的串口");
    return items;
  }, [ports, serial.data]);

  const save = () => {
    if (!canSave) return;
    create.mutate(
      {
        name,
        model: "so101",
        kit_variant: kitVariant,
        leader_port: leaderPort,
        follower_port: followerPort,
        leader_serial_number: stableSerialFor(leaderPort),
        follower_serial_number: stableSerialFor(followerPort),
        leader_voltage: 5,
        follower_voltage: followerVoltage,
        safety_confirmations: {
          workspace_clear: Boolean(safety.workspace_clear),
          power_wiring_checked: Boolean(safety.power_wiring_checked),
          voltage_checked: Boolean(safety.voltage_checked),
          emergency_stop_ready: Boolean(safety.emergency_stop_ready),
        },
      },
      { onSuccess: (profile) => navigate(`/setup/calibration?profile=${profile.id}`) },
    );
  };

  const beginIdentification = (role: ArmRole) => {
    setIdentification({
      role,
      phase: "unplug",
      baseline: ports.map((port) => ({ path: port.path, serialNumber: port.serial_number })),
      message: `电机电源保持断开，现在只拔下 ${role === "leader" ? "Leader" : "Follower"} 的 USB 线。`,
    });
  };

  const detectUnpluggedPort = async () => {
    if (!identification) return;
    const result = await serial.refetch();
    const currentPaths = new Set(result.data?.items.map((port) => port.path) ?? []);
    const missing = identification.baseline.filter((port) => !currentPaths.has(port.path));
    if (missing.length !== 1) {
      setIdentification({
        ...identification,
        message: missing.length === 0 ? "没有检测到端口消失。确认 USB 已拔下后重试。" : "一次消失了多个端口，请全部插回后重新开始。",
      });
      return;
    }
    const missingDevice = missing[0];
    if (!missingDevice) return;
    const found = missingDevice.path;
    if (identification.role === "leader") setLeaderPort(found);
    else setFollowerPort(found);
    setIdentification({
      ...identification,
      phase: "reconnect",
      found,
      foundSerial: missingDevice.serialNumber,
      message: `已识别 ${found}。请重新插回 USB，等设备出现后完成识别。`,
    });
  };

  const finishIdentification = async () => {
    if (!identification?.found) return;
    const result = await serial.refetch();
    const currentPorts = result.data?.items ?? [];
    const serialMatches = identification.foundSerial
      ? currentPorts.filter((port) => port.serial_number === identification.foundSerial)
      : [];
    const reconnected = currentPorts.find((port) => port.path === identification.found)
      ?? (serialMatches.length === 1 ? serialMatches[0] : undefined);
    if (!reconnected) {
      setIdentification({ ...identification, message: `${identification.found} 尚未重新出现，请检查 USB 后重试。` });
      return;
    }
    if (identification.role === "leader") setLeaderPort(reconnected.path);
    else setFollowerPort(reconnected.path);
    setIdentification(undefined);
  };

  return (
    <div className="page-stack narrow-page hardware-page">
      <section className="page-hero compact-hero">
        <div>
          <span className="eyebrow"><ShieldCheck size={15} /> Phase 2 · 第 2 步</span>
          <h1>先确认供电，再绑定两条机械臂</h1>
          <p>这一页只读取设备和保存配置，不会连接舵机总线或让机械臂运动。</p>
        </div>
        <button className="button button-secondary" disabled={serial.isFetching} onClick={() => void serial.refetch()}>
          <RefreshCw className={serial.isFetching ? "spin" : ""} size={16} /> {serial.isFetching ? "正在扫描" : "重新扫描"}
        </button>
      </section>

      <section className="setup-step card">
        <div className="setup-step-number">1</div>
        <div className="setup-step-body">
          <span className="section-kicker">必须逐项确认</span><h2>供电与工作区安全</h2>
          <fieldset className="variant-picker">
            <legend>你购买的是哪个版本？</legend>
            <label className={kitVariant === "standard" ? "selected" : ""}>
              <input type="radio" name="kit-variant" checked={kitVariant === "standard"} onChange={() => { setKitVariant("standard"); setSafety((current) => ({ ...current, voltage_checked: false })); }} />
              <span><strong>Standard 标准版</strong><small>Leader 和 Follower 都使用 5V</small></span>
            </label>
            <label className={kitVariant === "pro" ? "selected" : ""}>
              <input type="radio" name="kit-variant" checked={kitVariant === "pro"} onChange={() => { setKitVariant("pro"); setSafety((current) => ({ ...current, voltage_checked: false })); }} />
              <span><strong>Pro 专业版</strong><small>Leader 使用 5V，Follower 使用 12V</small></span>
            </label>
          </fieldset>
          <div className="voltage-grid">
            <div><Zap size={21} /><span><strong>Leader · 5V</strong><small>请使用 5V 电源，不要接 12V</small></span></div>
            <div><Zap size={21} /><span><strong>Follower · {followerVoltage}V</strong><small>{kitVariant === "standard" ? "标准版必须使用 5V" : "Pro 版 Follower 必须使用 12V"}，确认极性</small></span></div>
          </div>
          <div className="safety-checklist">
            {safetyItems.map(([key, label]) => (
              <label key={key} className={safety[key] ? "checked" : ""}>
                <input type="checkbox" checked={Boolean(safety[key])} onChange={(event) => setSafety((current) => ({ ...current, [key]: event.target.checked }))} />
                <span><Check size={14} /></span>{label}
              </label>
            ))}
          </div>
        </div>
      </section>

      <section className="setup-step card">
        <div className="setup-step-number">2</div>
        <div className="setup-step-body">
          <span className="section-kicker">自动发现</span><h2>识别 Leader 和 Follower 串口</h2>
          <p className="step-explanation">不确定哪个端口属于哪条臂时，使用下面的识别按钮；向导会让你一次只拔下一条 USB 线并自动比较结果。</p>
          {serial.isPending && <LoadingPanel message="正在枚举 USB 串口" />}
          {serial.error && <ErrorPanel error={serial.error} retry={() => void serial.refetch()} />}
          {blockers.length > 0 && <div className="blocker-box"><AlertTriangle size={18} /><div><strong>连接硬件前需先处理</strong>{blockers.map((item) => <p key={item}>{item}</p>)}{!serial.data?.current_user_has_permission && <code>sudo usermod -aG dialout $USER</code>}</div></div>}
          <div className="port-table">
            {ports.map((port) => <div key={port.path}><Usb size={18} /><span><strong>{port.path}</strong><small>{port.description ?? "USB 串口控制板"}{port.serial_number ? ` · 序列号 ${port.serial_number}` : " · 无 USB 序列号"}</small></span><em className={port.accessible ? "ok" : "warning"}>{port.accessible ? "可读写" : "缺少权限"}</em></div>)}
          </div>
          <div className="port-identification">
            <div><strong>不知道两条端口分别属于谁？</strong><p>向导会比较拔线前后的设备列表，不会打开串口。</p></div>
            {!identification && <div className="form-actions"><button className="button button-secondary" disabled={ports.length < 2} onClick={() => beginIdentification("leader")}>识别 Leader</button><button className="button button-secondary" disabled={ports.length < 2} onClick={() => beginIdentification("follower")}>识别 Follower</button></div>}
            {identification && <div className="identification-active"><span><RefreshCw size={16} /></span><div><strong>正在识别 {identification.role === "leader" ? "Leader" : "Follower"}</strong><p>{identification.message}</p></div><button className="button button-primary" disabled={serial.isFetching} onClick={() => void (identification.phase === "unplug" ? detectUnpluggedPort() : finishIdentification())}>{serial.isFetching ? "正在扫描…" : identification.phase === "unplug" ? "已拔下，开始检测" : "已插回，完成识别"}</button><button className="text-button" onClick={() => setIdentification(undefined)}>取消</button></div>}
          </div>
          <div className="role-select-grid">
            <label><span>Leader 端口</span><select value={leaderPort} onChange={(event) => setLeaderPort(event.target.value)}><option value="">请选择</option>{ports.map((port) => <option key={port.path} value={port.path}>{port.path}</option>)}</select></label>
            <label><span>Follower 端口</span><select value={followerPort} onChange={(event) => setFollowerPort(event.target.value)}><option value="">请选择</option>{ports.map((port) => <option key={port.path} value={port.path}>{port.path}</option>)}</select></label>
          </div>
          {leaderPort && leaderPort === followerPort && <p className="inline-error">Leader 和 Follower 不能使用同一端口。</p>}
        </div>
      </section>

      <section className="setup-step card">
        <div className="setup-step-number">3</div>
        <div className="setup-step-body">
          <span className="section-kicker">保存检查点</span><h2>创建硬件配置</h2>
          <label className="field"><span>配置名称</span><input value={name} maxLength={120} onChange={(event) => setName(event.target.value)} /></label>
          {create.error && <ErrorPanel error={create.error} />}
          <button className="button button-primary" disabled={!canSave || create.isPending} onClick={save}>
            {create.isPending ? "正在保存…" : "保存并进入舵机初始化"} <ArrowRight size={16} />
          </button>
        </div>
      </section>
      <div className="implementation-note"><Cpu size={17} /> 保存硬件配置不会打开串口；下一页的每次真实操作都会再次要求确认。</div>
    </div>
  );
}
