import React, { useEffect, useState } from "react";
import {
  Award,
  Bell,
  Bot,
  Briefcase,
  Calendar,
  ChevronRight,
  FileBarChart,
  Gauge,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Search,
  Scale,
  ChevronDown,
  MessageSquare,
  Settings,
  ShieldCheck,
  Sparkles,
  User,
  Users,
} from "lucide-react";
import { api } from "./api";
import { useAuth } from "./auth/AuthContext.jsx";
import ProtectedRoute from "./auth/ProtectedRoute.jsx";
import { Badge, Loading } from "./components.jsx";
import Agent from "./pages/Agent.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Emails from "./pages/Emails.jsx";
import EmployeePortal from "./pages/EmployeePortal.jsx";
import Employees from "./pages/Employees.jsx";
import Feedback from "./pages/Feedback.jsx";
import FirstLoginPassword from "./pages/FirstLoginPassword.jsx";
import Login from "./pages/Login.jsx";
import Landing from "./pages/Landing.jsx";
import ManagerEmployees from "./pages/ManagerEmployees.jsx";
import Projects from "./pages/Projects.jsx";
import { AdminReports, AdminSettings, ManagerIntelligence, TeamsOverview } from "./pages/RoleViews.jsx";
import Tasks from "./pages/Tasks.jsx";
import UserManagement from "./pages/UserManagement.jsx";

const ROLE_NAV = {
  admin: [
    ["dashboard", "Dashboard", LayoutDashboard],
    ["users", "User Management", ShieldCheck],
    ["projects", "Projects", Briefcase],
    ["teams", "Teams", Users],
    ["employees", "Employees", User],
    ["tasks", "Tasks", ListChecks],
    ["reports", "Reports", FileBarChart],
    ["settings", "Settings", Settings],
  ],
  manager: [
    ["dashboard", "Dashboard", LayoutDashboard],
    ["projects", "My Projects", Briefcase],
    ["teams", "Team Workload", Users],
    ["employees", "Employee Management", User],
    ["tasks", "Tasks", ListChecks],
    ["intelligence", "WorkBalance Intelligence", Sparkles],
    ["agent", "AI Agent Decisions", Bot],
    ["reports", "Reports", FileBarChart],
  ],
  employee: [
    ["my-dashboard", "My Dashboard", LayoutDashboard],
    ["my-profile", "My Work Profile", User],
    ["my-tasks", "My Tasks", ListChecks],
    ["my-schedule", "My Schedule", Calendar],
    ["my-workload", "My Workload", Gauge],
    ["my-skills", "My Skills & Growth", Award],
    ["feedback-support", "Feedback & Support", MessageSquare],
    ["notifications", "Notifications", Bell],
  ],
};

const DEFAULT_PAGE = {
  admin: "dashboard",
  manager: "dashboard",
  employee: "my-dashboard",
};

const EXTRA_LABELS = {
  agent: "AI Agent",
  emails: "Emails",
};

export default function App() {
  const { user, loading, logout } = useAuth();
  const [page, setPage] = useState("dashboard");
  const [authView, setAuthView] = useState("landing");
  const [health, setHealth] = useState(null);
  const [tick, setTick] = useState(0);
  const [searchQuery, setSearchQuery] = useState("");

  const refresh = () => setTick((t) => t + 1);
  const logoutToLogin = async () => {
    setAuthView("login");
    await logout();
  };

  useEffect(() => {
    if (user) {
      setPage(DEFAULT_PAGE[user.role] || "dashboard");
    }
  }, [user?.id, user?.role]);

  useEffect(() => {
    api.get("/health").then((r) => setHealth(r.data)).catch(() => setHealth({ status: "down" }));
  }, [tick]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <Loading text="Loading WorkBalance session..." />
      </div>
    );
  }

  if (user?.must_change_password) {
    return <FirstLoginPassword />;
  }

  if (authView === "landing") {
    return <Landing onLogin={() => setAuthView("login")} />;
  }

  if (authView === "login") {
    return <Login onBack={() => setAuthView("landing")} onSuccess={() => setAuthView("app")} />;
  }

  if (!user) {
    return <Login onBack={() => setAuthView("landing")} onSuccess={() => setAuthView("app")} />;
  }

  const navItems = ROLE_NAV[user.role] || [];
  const pageName =
    navItems.find(([id]) => id === page)?.[1] ||
    EXTRA_LABELS[page] ||
    navItems[0]?.[1] ||
    "Dashboard";
  const home = DEFAULT_PAGE[user.role] || "dashboard";
  const roleBadgeTone = { admin: "red", manager: "blue", employee: "green" }[user.role] || "gray";
  const initials = user.full_name.split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
  const searchPage = (event) => {
    if (event.key !== "Enter" || !searchQuery.trim()) return;
    const match = navItems.find(([, label]) => label.toLowerCase().includes(searchQuery.trim().toLowerCase()));
    if (match) setPage(match[0]);
    setSearchQuery("");
  };

  const renderPage = () => {
    if (user.role === "admin") {
      switch (page) {
        case "dashboard":
          return <Dashboard go={setPage} tick={tick} refresh={refresh} />;
        case "users":
          return (
            <ProtectedRoute allowedRoles={["admin"]} onUnauthorizedRedirect={() => setPage(home)}>
              <UserManagement tick={tick} refresh={refresh} />
            </ProtectedRoute>
          );
        case "projects":
          return <Projects go={setPage} tick={tick} refresh={refresh} />;
        case "teams":
          return <TeamsOverview tick={tick} title="Company Teams & Departments" subtitle="Workload distribution across all departments and teams." />;
        case "employees":
          return <Employees go={setPage} tick={tick} refresh={refresh} />;
        case "tasks":
          return <Tasks go={setPage} tick={tick} refresh={refresh} />;
        case "reports":
          return <AdminReports go={setPage} tick={tick} />;
        case "settings":
          return <AdminSettings go={setPage} refresh={refresh} />;
        case "agent":
          return <Agent go={setPage} tick={tick} refresh={refresh} />;
        case "emails":
          return <Emails go={setPage} tick={tick} refresh={refresh} />;
        default:
          return <Dashboard go={setPage} tick={tick} refresh={refresh} />;
      }
    }

    if (user.role === "manager") {
      switch (page) {
        case "dashboard":
          return <Dashboard go={setPage} tick={tick} refresh={refresh} />;
        case "projects":
          return <Projects go={setPage} tick={tick} refresh={refresh} />;
        case "teams":
          return <TeamsOverview tick={tick} title="Teams & Employees" subtitle="Employees belonging to your authorized projects and department." />;
        case "employees":
          return <ManagerEmployees tick={tick} refresh={refresh} />;
        case "tasks":
          return <Tasks go={setPage} tick={tick} refresh={refresh} />;
        case "intelligence":
          return <ManagerIntelligence go={setPage} tick={tick} />;
        case "agent":
          return <Agent go={setPage} tick={tick} refresh={refresh} />;
        case "reports":
          return <Feedback tick={tick} />;
        default:
          return <Dashboard go={setPage} tick={tick} refresh={refresh} />;
      }
    }

    // Employee role
    if (page === "notifications") {
      return <Emails go={setPage} tick={tick} refresh={refresh} />;
    }
    return <EmployeePortal section={page} go={setPage} tick={tick} refresh={refresh} />;
  };

  return (
    <div className="wb-shell min-h-screen text-slate-100 md:flex">
      <aside className="wb-sidebar flex w-full flex-col justify-between p-3 md:min-h-screen md:w-64 md:p-4">
        <div>
          <div className="flex items-center gap-2.5 px-2 py-2 md:py-3">
            <div className="wb-brand-icon flex h-10 w-10 flex-none items-center justify-center rounded-2xl bg-gradient-to-br from-violet-500 to-violet-700 font-bold text-white shadow-md shadow-violet-500/20">
              <Scale size={24}/>
            </div>
            <div>
              <div className="font-bold leading-tight text-slate-900">WorkBalance</div>
              <div className="text-xs text-slate-400 capitalize">{user.role} Workspace</div>
            </div>
          </div>

          <section className="wb-sidebar-promo mt-7 hidden overflow-hidden rounded-2xl p-4 md:block">
            <span className="wb-promo-spark"><Sparkles size={16}/></span>
            <p className="mt-2 text-sm font-bold text-slate-900">Work smarter, together</p>
            <p className="mt-1 text-xs leading-relaxed text-slate-500">Let AI help balance your team's workload.</p>
            <button onClick={() => setPage(user.role === "employee" ? "my-skills" : "agent")} className="wb-promo-link mt-3 inline-flex items-center gap-1 text-xs font-bold">Explore WorkBalance <ChevronRight size={14}/></button>
            <img src="/workbalance-hero.svg" alt="Friendly WorkBalance AI assistant" className="wb-promo-art"/>
          </section>

          <nav className="mt-6 flex gap-1 overflow-x-auto pb-2 md:block md:space-y-1 md:overflow-visible">
            {navItems.map(([id, label, Icon]) => {
              const active = page === id;
              return (
                <button
                  key={id}
                  onClick={() => setPage(id)}
                  aria-current={active ? "page" : undefined}
                  className={
                    "flex shrink-0 items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium transition-colors md:w-full " +
                    (active ? "bg-violet-500/10 text-violet-800 ring-1 ring-violet-300/50" : "text-slate-500 hover:bg-violet-50 hover:text-violet-800")
                  }
                >
                  <Icon size={18} className={active ? "text-violet-600" : "text-slate-500"} />
                  <span className="whitespace-nowrap">{label}</span>
                </button>
              );
            })}
          </nav>
        </div>

        <div className="mt-8 space-y-3 border-t border-violet-100 pt-4">
          <div className="rounded-xl bg-white/5 p-3">
            <div className="flex items-center justify-between gap-2">
              <p className="truncate text-xs font-bold text-slate-100">{user.full_name}</p>
              <Badge tone={roleBadgeTone}>{user.role}</Badge>
            </div>
            <p className="mt-0.5 truncate text-[11px] text-slate-400">{user.email}</p>
          </div>

          <div className="flex items-center justify-between px-2 text-xs text-slate-400">
            <span>API Status</span>
            <span className={"flex items-center gap-1.5 font-medium " + (health?.status === "ok" ? "text-emerald-600" : "text-amber-600")}>
              <span className={"h-2 w-2 rounded-full " + (health?.status === "ok" ? "bg-emerald-500 animate-pulse" : "bg-amber-500")} />
              {health?.status === "ok" ? "Connected" : "Offline"}
            </span>
          </div>

          <button
            onClick={logoutToLogin}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs font-semibold text-slate-300 transition-colors hover:bg-rose-500/10 hover:text-rose-200"
          >
            <LogOut size={14} />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      <main className="wb-main flex-1">
        <header className="wb-topbar mb-5 flex flex-wrap items-center justify-between gap-4">
          <label className="wb-search flex min-w-0 flex-1 items-center gap-3 rounded-full px-4 py-2.5 sm:max-w-[470px]">
            <Search size={18} className="shrink-0 text-violet-700"/>
            <input aria-label="Search pages" value={searchQuery} onChange={(event) => setSearchQuery(event.target.value)} onKeyDown={searchPage} placeholder="Search pages... (press Enter)" className="min-w-0 flex-1 bg-transparent text-sm text-slate-800 outline-none placeholder:text-slate-500"/>
          </label>
          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block"><p className="text-sm font-semibold text-slate-900">{user.full_name}</p><p className="text-[11px] capitalize text-slate-500">{user.role}</p></div>
            <div className="wb-user-avatar" aria-label={`${user.full_name} profile`}>{initials}</div>
            <ChevronDown size={16} className="text-slate-500"/>
          </div>
        </header>

        <div className="wb-page-heading mb-4 flex items-center gap-2 text-xs font-semibold uppercase tracking-[.13em] text-violet-700"><ChevronRight size={14}/><span>{pageName}</span></div>

        {renderPage()}
      </main>
    </div>
  );
}
