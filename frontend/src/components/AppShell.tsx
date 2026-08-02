import type { LucideIcon } from "lucide-react";
import {
  Activity,
  BarChart3,
  Bot,
  Boxes,
  Camera,
  ChevronRight,
  CircleHelp,
  ClipboardCheck,
  Database,
  Home,
  Menu,
  Play,
  Settings,
  Sparkles,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { NavLink, useLocation } from "react-router-dom";

import { useBackendHealth, useSystemInfo } from "../api/queries";

type NavItem = {
  label: string;
  icon: LucideIcon;
  href?: string;
  badge?: string;
};

const primaryNavigation: NavItem[] = [
  { label: "总览", icon: Home, href: "/" },
  { label: "环境体检", icon: ClipboardCheck, href: "/setup/environment" },
  { label: "硬件设置", icon: Bot, href: "/setup/hardware" },
  { label: "舵机与校准", icon: Settings, href: "/setup/calibration" },
  { label: "相机设置", icon: Camera, href: "/setup/camera" },
  { label: "遥操作", icon: Activity, href: "/operate" },
  { label: "采集", icon: Camera, href: "/capture" },
  { label: "数据质检", icon: Database, href: "/datasets" },
  { label: "训练", icon: BarChart3, href: "/training" },
  { label: "模型", icon: Boxes, href: "/models" },
  { label: "推理", icon: Play, href: "/inference" },
];

const secondaryNavigation: NavItem[] = [
  { label: "设置", icon: Settings, href: "/settings" },
];

const titles: Record<string, { section: string; title: string }> = {
  "/": { section: "工作台", title: "总览" },
  "/setup/environment": { section: "初始设置", title: "环境体检" },
  "/setup/hardware": { section: "初始设置", title: "硬件与供电" },
  "/setup/calibration": { section: "初始设置", title: "舵机初始化与校准" },
  "/setup/motors/session": { section: "初始设置", title: "舵机初始化" },
  "/setup/calibration/numeric": { section: "初始设置", title: "数值辅助校准" },
  "/setup/camera": { section: "初始设置", title: "相机与深度流" },
  "/operate": { section: "操作", title: "遥操作" },
  "/operate/session": { section: "操作", title: "实时遥操作" },
  "/capture": { section: "数据", title: "采集配方" },
  "/capture/session": { section: "数据", title: "采集会话" },
  "/datasets": { section: "数据", title: "本地数据集" },
  "/replay/session": { section: "数据", title: "安全回放" },
  "/training": { section: "模型", title: "训练配置" },
  "/training/session": { section: "模型", title: "训练会话" },
  "/models": { section: "模型", title: "模型资产" },
  "/inference": { section: "推理", title: "模型推理" },
  "/inference/session": { section: "推理", title: "推理会话" },
  "/settings": { section: "工作台", title: "设置与诊断" },
};

function Brand() {
  return (
    <NavLink className="brand" to="/" aria-label="返回 ArmCanvas 总览">
      <span className="brand-mark" aria-hidden="true">
        <span />
        <span />
        <span />
      </span>
      <strong>ArmCanvas</strong>
    </NavLink>
  );
}

function Navigation({ onNavigate }: { onNavigate: () => void }) {
  const renderItem = (item: NavItem) => {
    const Icon = item.icon;
    if (!item.href) {
      return (
        <div className="nav-item nav-item-disabled" key={item.label} aria-disabled="true">
          <Icon size={19} strokeWidth={1.8} />
          <span>{item.label}</span>
          <small>{item.badge}</small>
        </div>
      );
    }
    return (
      <NavLink
        className={({ isActive }) => `nav-item${isActive ? " active" : ""}`}
        key={item.label}
        to={item.href}
        onClick={onNavigate}
      >
        <Icon size={19} strokeWidth={1.8} />
        <span>{item.label}</span>
        <ChevronRight className="nav-chevron" size={15} />
      </NavLink>
    );
  };

  return (
    <nav className="sidebar-nav" aria-label="主导航">
      <p className="nav-heading">开始使用</p>
      {primaryNavigation.map(renderItem)}
      <p className="nav-heading nav-heading-spaced">管理</p>
      {secondaryNavigation.map(renderItem)}
    </nav>
  );
}

function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <>
      <aside className={`sidebar${open ? " sidebar-open" : ""}`}>
        <div className="sidebar-brand-row">
          <Brand />
          <button className="icon-button sidebar-close" onClick={onClose} aria-label="关闭导航">
            <X size={20} />
          </button>
        </div>
        <Navigation onNavigate={onClose} />
        <div className="sidebar-help">
          <span className="help-icon"><CircleHelp size={18} /></span>
          <div>
            <strong>第一次使用？</strong>
            <p>每一步都会解释原因和完成条件。</p>
          </div>
        </div>
        <div className="phase-chip">
          <Sparkles size={15} />
          <span>Phase 6 · 发布加固</span>
        </div>
      </aside>
      {open && <button className="sidebar-backdrop" aria-label="关闭导航" onClick={onClose} />}
    </>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();
  const health = useBackendHealth();
  const info = useSystemInfo();
  const current = location.pathname.startsWith("/datasets/")
    ? { section: "数据", title: "Episode 质检" }
    : titles[location.pathname] ?? { section: "ArmCanvas", title: "工作台" };
  const online = health.isSuccess;

  return (
    <div className="app-shell">
      <Sidebar open={menuOpen} onClose={() => setMenuOpen(false)} />
      <div className="app-main">
        <header className="topbar">
          <div className="topbar-left">
            <button className="icon-button menu-button" onClick={() => setMenuOpen(true)} aria-label="打开导航">
              <Menu size={21} />
            </button>
            <div className="breadcrumb">
              <span>{current.section}</span>
              <ChevronRight size={14} />
              <strong>{current.title}</strong>
            </div>
          </div>
          <div className="topbar-actions">
            <div className={`connection-pill ${online ? "online" : "offline"}`}>
              {online ? <Wifi size={15} /> : <WifiOff size={15} />}
              <span>{online ? "后端已连接" : health.isPending ? "正在连接" : "后端未连接"}</span>
            </div>
            <div className={`mode-pill ${info.data?.hardware_writes_enabled ? "hardware-mode" : ""}`}><Bot size={16} /> {info.data?.hardware_writes_enabled ? "真实硬件" : "硬件写入已停用"}</div>
            <div className="avatar" aria-label="本地用户">本地</div>
          </div>
        </header>
        <main className="page-content">{children}</main>
      </div>
    </div>
  );
}
