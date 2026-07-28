import { AlertTriangle, ArrowRight, Camera, CheckCircle2, Eye, RefreshCw, Save, Video } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { cameraPreviewUrl, type CameraConfigCreate } from "../api/client";
import { useCameraConfigs, useCameraDiscovery, useCreateCameraConfig, useHardwareProfiles, useProbeCamera } from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";

type Backend = "opencv" | "realsense" | "orbbec";

export function CameraSetupPage() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const profiles = useHardwareProfiles();
  const discovery = useCameraDiscovery();
  const profileId = params.get("profile") ?? profiles.data?.items[0]?.id;
  const configs = useCameraConfigs(profileId);
  const create = useCreateCameraConfig();
  const probe = useProbeCamera();
  const [backend, setBackend] = useState<Backend>("opencv");
  const [path, setPath] = useState("");
  const [deviceId, setDeviceId] = useState("");
  const [name, setName] = useState("前视相机");
  const [width, setWidth] = useState(640);
  const [height, setHeight] = useState(480);
  const [fps, setFps] = useState(30);
  const [fourcc, setFourcc] = useState("MJPG");
  const [rotation, setRotation] = useState<0 | 90 | 180 | 270>(0);
  const [useDepth, setUseDepth] = useState(false);
  const [previewId, setPreviewId] = useState<string>();
  const [previewError, setPreviewError] = useState("");
  const [probedConfig, setProbedConfig] = useState("");
  const devices = discovery.data?.devices.filter((device) => device.backend === backend) ?? [];
  const backendInfo = discovery.data?.backends.find((item) => item.id === backend);
  const probeInput = useMemo(
    () => ({ backend, path, device_id: deviceId || null, use_depth: useDepth, width, height, fps, fourcc: backend === "realsense" ? null : fourcc || null, rotation }),
    [backend, path, deviceId, useDepth, width, height, fps, fourcc, rotation],
  );
  const probeKey = JSON.stringify(probeInput);
  const cameraVerified = Boolean(probe.data?.frame_received && (!useDepth || probe.data.depth_frame_received) && probedConfig === probeKey);
  const valuesValid = width >= 160 && width <= 7680 && height >= 120 && height <= 4320 && fps >= 1 && fps <= 240;
  const canSave = Boolean(profileId && name.trim() && path && valuesValid && cameraVerified);

  const selectBackend = (next: Backend) => {
    setBackend(next);
    setPath("");
    setDeviceId("");
    setUseDepth(false);
    setProbedConfig("");
    probe.reset();
  };
  const selectDevice = (selectedPath: string) => {
    const device = devices.find((item) => item.path === selectedPath);
    setPath(selectedPath);
    setDeviceId(device?.device_id ?? "");
    setProbedConfig("");
  };
  const save = () => {
    if (!profileId || !path) return;
    create.mutate({ profile_id: profileId, name, ...probeInput } as CameraConfigCreate);
  };

  return (
    <div className="page-stack narrow-page camera-page">
      <section className="page-hero compact-hero">
        <div><span className="eyebrow"><Camera size={15} /> Phase 6 · 相机向导</span><h1>先选相机类型，再验证彩色与深度流</h1><p>发现和保存不会占用设备。只有“取帧测试”和实时预览会打开相机；采集前还会执行 USB 带宽检查。</p></div>
        <button className="button button-secondary" disabled={discovery.isFetching} onClick={() => void discovery.refetch()}><RefreshCw className={discovery.isFetching ? "spin" : ""} size={15} /> {discovery.isFetching ? "正在枚举" : "重新枚举"}</button>
      </section>
      {profiles.error && <ErrorPanel error={profiles.error} retry={() => void profiles.refetch()} />}
      {!profiles.isPending && !profiles.data?.items.length && <div className="blocker-box"><AlertTriangle size={18} /><div><strong>还没有硬件配置</strong><p>先完成供电确认、端口绑定和机械臂校准。</p><button className="text-button" onClick={() => navigate("/setup/hardware")}>前往硬件设置 <ArrowRight size={14} /></button></div></div>}
      {profiles.data?.items.length ? <label className="profile-picker"><span>当前硬件配置</span><select value={profileId} onChange={(event) => { setPreviewId(undefined); setPreviewError(""); setParams({ profile: event.target.value }); }}>{profiles.data.items.map((profile) => <option key={profile.id} value={profile.id}>{profile.name}</option>)}</select></label> : null}
      {discovery.isPending && <LoadingPanel message="正在枚举 V4L2 与 RealSense 设备" />}
      {discovery.error && <ErrorPanel error={discovery.error} retry={() => void discovery.refetch()} />}
      <section className="card camera-config-card">
        <div className="card-heading"><div><span className="section-kicker">新相机</span><h2>选择采集后端</h2></div><span className="capability-badge"><Video size={14} /> 按能力启用</span></div>
        <div className="camera-backend-grid">
          {discovery.data?.backends.map((item) => <button key={item.id} className={`camera-backend${backend === item.id ? " selected" : ""}`} onClick={() => selectBackend(item.id)}><strong>{item.title}</strong><small>{item.supports_depth ? "彩色 + 深度" : item.recording_support === "rgb_only" ? "仅 RGB" : "彩色"}</small><em>{item.dependency_available ? "依赖可用" : "缺少依赖"}</em></button>)}
        </div>
        {backendInfo && <div className={backendInfo.dependency_available ? "guide-note" : "blocker-box"}><AlertTriangle size={16} /><p>{backendInfo.note}</p></div>}
        <div className="camera-form-grid">
          <label className="field"><span>用途名称</span><input value={name} maxLength={120} onChange={(event) => setName(event.target.value)} /></label>
          <label className="field"><span>{backend === "realsense" ? "序列号设备" : "视频节点"}</span><select value={path} onChange={(event) => selectDevice(event.target.value)}><option value="">请选择自动发现的设备</option>{devices.map((device) => <option key={`${device.backend}-${device.path}`} value={device.path}>{device.name} · {device.device_id}</option>)}</select></label>
          <label className="field"><span>宽度</span><input type="number" min={160} max={7680} value={width} onChange={(event) => setWidth(Number(event.target.value))} /></label>
          <label className="field"><span>高度</span><input type="number" min={120} max={4320} value={height} onChange={(event) => setHeight(Number(event.target.value))} /></label>
          <label className="field"><span>帧率</span><input type="number" min={1} max={240} value={fps} onChange={(event) => setFps(Number(event.target.value))} /></label>
          {backend !== "realsense" && <label className="field"><span>FOURCC</span><select value={fourcc} onChange={(event) => setFourcc(event.target.value)}><option value="MJPG">MJPG（推荐）</option><option value="YUYV">YUYV</option><option value="">自动</option></select></label>}
          <label className="field"><span>画面旋转</span><select value={rotation} onChange={(event) => setRotation(Number(event.target.value) as 0 | 90 | 180 | 270)}><option value={0}>0°</option><option value={90}>90°</option><option value={180}>180°</option><option value={270}>270°</option></select></label>
          {backend === "realsense" && <label className="check-option"><input type="checkbox" checked={useDepth} onChange={(event) => { setUseDepth(event.target.checked); setProbedConfig(""); }} /><span><strong>同时采集深度流</strong><small>会增加 USB 带宽和磁盘占用</small></span></label>}
        </div>
        {!valuesValid && <p className="inline-error">宽度需为 160–7680，高度需为 120–4320，帧率需为 1–240。</p>}
        {!devices.length && !discovery.isPending && <p className="inline-error">没有发现该类型设备。请检查 USB 连接、权限和对应 SDK。</p>}
        <div className="form-actions"><button className="button button-secondary" disabled={!path || !valuesValid || !backendInfo?.dependency_available || probe.isPending} onClick={() => probe.mutate(probeInput, { onSuccess: () => setProbedConfig(probeKey) })}><Eye size={15} /> {probe.isPending ? "正在取帧…" : "彩色 / 深度取帧测试"}</button><button className="button button-primary" disabled={!canSave || create.isPending} onClick={save}><Save size={15} /> {cameraVerified ? "保存配置" : "先完成取帧测试"}</button></div>
        {probe.data && <div className="success-box"><CheckCircle2 size={17} /><span><strong>成功读取{probe.data.depth_frame_received ? "彩色与深度" : "彩色"}画面</strong><small>{probe.data.width}×{probe.data.height} · {probe.data.fps.toFixed(1)} FPS · {probe.data.backend}</small></span></div>}
        {probe.error && <ErrorPanel error={probe.error} />}{create.error && <ErrorPanel error={create.error} />}
      </section>
      <section className="section-block"><div className="section-heading-row"><div><span className="section-kicker">已保存</span><h2>相机配置</h2></div></div>{configs.error && <ErrorPanel error={configs.error} retry={() => void configs.refetch()} />}<div className="saved-camera-grid">{configs.data?.items.map((config) => <div className="saved-camera card" key={config.id}><div><Camera size={18} /><span><strong>{config.name}</strong><small>{config.backend} · {config.path} · {config.width}×{config.height} @{config.fps}{config.use_depth ? " · 深度" : ""}</small></span></div><button className="button button-secondary" onClick={() => { setPreviewError(""); setPreviewId((current) => current === config.id ? undefined : config.id); }}>{previewId === config.id ? "停止预览" : "开始预览"}</button>{previewId === config.id && <div className="camera-preview"><img src={cameraPreviewUrl(config.id)} alt={`${config.name} 实时预览`} onLoad={() => setPreviewError("")} onError={() => setPreviewError("预览连接失败。请停止预览，确认摄像头未被其他程序占用后重试。")} />{previewError && <p className="inline-error">{previewError}</p>}</div>}</div>)}</div></section>
      <button className="button button-primary" disabled={!configs.data?.items.length} onClick={() => navigate(`/operate?profile=${profileId}`)}>下一步：遥操作验证 <ArrowRight size={16} /></button>
    </div>
  );
}
