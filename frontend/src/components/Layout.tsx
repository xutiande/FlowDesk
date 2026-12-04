import type { ReactNode } from "react";

import { useAuth } from "../context/AuthContext";
import { ROLE_LABELS } from "../types";
import { Avatar } from "./Badges";
import { AuditIcon, BrandMark, LogOutIcon, TicketIcon, UsersIcon } from "./Icons";

export type AppView = "tickets" | "users" | "audit";

interface NavItem {
  id: AppView;
  label: string;
  icon: ReactNode;
  adminOnly?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { id: "tickets", label: "工单", icon: <TicketIcon size={19} /> },
  { id: "users", label: "用户管理", icon: <UsersIcon size={19} />, adminOnly: true },
  { id: "audit", label: "审计日志", icon: <AuditIcon size={19} />, adminOnly: true },
];

export function Layout({
  current,
  onNavigate,
  children,
}: {
  current: AppView;
  onNavigate: (view: AppView) => void;
  children: ReactNode;
}) {
  const { user, logout } = useAuth();
  if (!user) return null;

  const canSeeAdmin = user.role === "admin";
  const roleLabel = ROLE_LABELS[user.role];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand__mark">
            <BrandMark size={34} />
          </span>
          <span className="brand__text">
            <strong>FlowDesk</strong>
            <small>企业工单台</small>
          </span>
        </div>

        <nav className="nav" aria-label="主导航">
          <span className="nav__label">工作台</span>
          {NAV_ITEMS.filter((item) => !item.adminOnly || canSeeAdmin).map((item) => (
            <button
              key={item.id}
              type="button"
              className={current === item.id ? "nav__item nav__item--active" : "nav__item"}
              onClick={() => onNavigate(item.id)}
              aria-current={current === item.id ? "page" : undefined}
            >
              <span className="nav__icon">{item.icon}</span>
              {item.label}
            </button>
          ))}
        </nav>

        <div className="sidebar__footer">
          <div className="sidebar__meta">
            <span className="status-dot" />
            <span>FastAPI · JWT 已启用</span>
          </div>
          <div className="user-card">
            <Avatar id={user.id} name={user.full_name} />
            <div className="user-card__text">
              <strong>{user.full_name}</strong>
              <span>{roleLabel}</span>
            </div>
            <button type="button" className="icon-button" onClick={logout} title="退出登录" aria-label="退出登录">
              <LogOutIcon size={17} />
            </button>
          </div>
        </div>
      </aside>

      <main className="main">
        <div className="main__inner">{children}</div>
      </main>
    </div>
  );
}
