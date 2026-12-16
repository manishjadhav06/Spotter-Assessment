import {
  BarChart3,
  ClipboardList,
  FileText,
  LayoutDashboard,
  LogOut,
  MapPinned,
  Moon,
  Settings,
  Sun,
  Users,
} from "lucide-react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";

import { useAuthStore } from "../stores/authStore";
import { useUiStore } from "../stores/uiStore";
import type { User } from "../types/api";

const navigation = [
  { to: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { to: "/planner", label: "Trip planner", icon: MapPinned },
  { to: "/trips", label: "Trips", icon: ClipboardList },
  { to: "/logs", label: "ELD logs", icon: FileText },
  { to: "/reports", label: "Reports", icon: BarChart3 },
];

const pageTitles: Record<string, string> = {
  "/dashboard": "Overview",
  "/planner": "Trip planner",
  "/trips": "Your trips",
  "/logs": "ELD logbook",
  "/reports": "Reports",
  "/settings": "Settings",
  "/team": "Team management",
};

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

function NavigationLink({
  to,
  label,
  icon: Icon,
}: {
  to: string;
  label: string;
  icon: typeof LayoutDashboard;
}) {
  return (
    <NavLink
      to={to}
      className={({ isActive }) =>
        `nav-link${isActive ? " nav-link-active" : ""}`
      }
    >
      <Icon size={18} strokeWidth={1.8} aria-hidden="true" />
      <span>{label}</span>
    </NavLink>
  );
}

export function AppShell({ user }: { user: User }) {
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const clearAuth = useAuthStore((state) => state.clear);
  const theme = useUiStore((state) => state.theme);
  const toggleTheme = useUiStore((state) => state.toggleTheme);
  const currentTitle =
    Object.entries(pageTitles).find(
      ([path]) =>
        location.pathname === path ||
          location.pathname.startsWith(`${path}/`),
    )?.[1] ?? "LogPilot";

  function signOut() {
    clearAuth();
    queryClient.clear();
    navigate("/login", { replace: true });
  }

  return (
    <div className="app-frame">
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <aside className="sidebar">
        <NavLink className="brand-lockup" to="/dashboard" aria-label="LogPilot home">
          <span className="brand-mark">
            <span />
            <span />
            <span />
          </span>
          <span className="brand-word">Log<span>Pilot</span></span>
        </NavLink>

        <div className="workspace-switcher">
          <div className="workspace-avatar">LP</div>
          <div className="workspace-label">
            <strong>LogPilot fleet</strong>
            <span>Operations workspace</span>
          </div>
          <span className="workspace-caret" aria-hidden="true">⌄</span>
        </div>

        <p className="nav-caption">WORKSPACE</p>
        <nav className="primary-nav" aria-label="Main navigation">
          {navigation.map((item) => (
            <NavigationLink key={item.to} {...item} />
          ))}
          {user.role === "admin" && (
            <NavigationLink to="/team" label="Team" icon={Users} />
          )}
        </nav>

        <div className="sidebar-bottom">
          <div className="compliance-card">
            <div className="compliance-card-icon">✓</div>
            <div>
              <strong>Plan with confidence</strong>
              <span>HOS-aware, every mile.</span>
            </div>
          </div>
          <NavigationLink to="/settings" label="Settings" icon={Settings} />
          <button className="profile-button" onClick={signOut}>
            <span className="avatar">{initials(user.name)}</span>
            <span className="profile-copy">
              <strong>{user.name}</strong>
              <span>{user.role}</span>
            </span>
            <LogOut size={16} aria-hidden="true" />
          </button>
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <div className="mobile-brand">
            <span className="brand-mark brand-mark-small">
              <span />
              <span />
              <span />
            </span>
            <span className="brand-word">Log<span>Pilot</span></span>
          </div>
          <div className="breadcrumb">
            <span>Workspace</span>
            <span className="breadcrumb-divider">/</span>
            <strong>{currentTitle}</strong>
          </div>
          <div className="topbar-actions">
            <span className="today-label">
              {new Intl.DateTimeFormat("en-US", {
                weekday: "short",
                month: "short",
                day: "numeric",
              }).format(new Date())}
            </span>
            <button
              className="icon-button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
              title={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
            >
              {theme === "light" ? <Moon size={18} /> : <Sun size={18} />}
            </button>
            <button className="topbar-avatar" onClick={() => navigate("/settings")} aria-label="Open profile settings">
              {initials(user.name)}
            </button>
          </div>
        </header>

        <main className="main-content" id="main-content" tabIndex={-1}>
          <Outlet context={user} />
        </main>
      </div>

      <nav className="mobile-nav" aria-label="Mobile navigation">
        {navigation
          .filter((item) => ["/dashboard", "/planner", "/trips", "/logs"].includes(item.to))
          .map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `mobile-nav-link${isActive ? " mobile-nav-link-active" : ""}`
                }
              >
                <Icon size={19} aria-hidden="true" />
                <span>{item.label === "Trip planner" ? "Plan" : item.label}</span>
              </NavLink>
            );
          })}
        <NavLink
          to="/settings"
          className={({ isActive }) =>
            `mobile-nav-link${isActive ? " mobile-nav-link-active" : ""}`
          }
        >
          <Settings size={19} aria-hidden="true" />
          <span>Profile</span>
        </NavLink>
      </nav>
    </div>
  );
}
