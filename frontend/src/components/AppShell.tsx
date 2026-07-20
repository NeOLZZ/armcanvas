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
  FlaskConical,
  Home,
  Menu,
  Settings,
  Sparkles,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { NavLink, useLocation } from "react-router-dom";

import { useBackendHealth } from "../api/queries";

type NavItem = {
  label: string;
  icon: LucideIcon;
  href?: string;
  badge?: string;
};

const primaryNavigation: NavItem[] = [
  { label: "总览", icon: Home, href: "/" },
  { label: "初始设置", icon: ClipboardCheck, href: "/setup/environment" },
  { label: "操作", icon: Activity, badge: "后续" },
  { label: "采集", icon: Camera, badge: "后续" },
  { label: "数据", icon: Database, badge: "后续" },
  { label: "训练", icon: BarChart3, badge: "后续" },
  { label: "评估", icon: FlaskConical, badge: "后续" },
];

const secondaryNavigation: NavItem[] = [
  { label: "任务中心", icon: Boxes, href: "/tasks" },
  { label: "设置", icon: Settings, badge: "后续" },
];

const titles: Record<string, { section: string; title: string }> = {
  "/": { section: "工作台", title: "总览" },
  "/setup/environment": { section: "初始设置", title: "环境体检" },
  "/tasks": { section: "工作台", title: "任务中心" },
};

function Brand() {
  return (
    <NavLink className="brand" to="/" aria-label="返回 ArmCanvas 总览">
      <span className="brand-mark" aria-hidden="true">
        <span />
        <span />
        <span />
      </span>
      <span>
        <strong>ArmCanvas</strong>
        <small>机械臂学习工作台</small>
      </span>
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
          <span>Phase 1 · 安全 Mock 模式</span>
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
  const current = titles[location.pathname] ?? { section: "ArmCanvas", title: "工作台" };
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
            <div className="mode-pill"><Bot size={16} /> Mock 模式</div>
            <div className="avatar" aria-label="本地用户">本地</div>
          </div>
        </header>
        <main className="page-content">{children}</main>
      </div>
    </div>
  );
}
