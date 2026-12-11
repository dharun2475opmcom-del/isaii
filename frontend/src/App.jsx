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
  const [health, setHealth] = useState(null);
  const [tick, setTick] = useState(0);

  const refresh = () => setTick((t) => t + 1);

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

  if (!user) {
    return <Login />;
  }
  if (user.must_change_password) {
    return <FirstLoginPassword />;
  }

  const navItems = ROLE_NAV[user.role] || [];
  const pageName =
    navItems.find(([id]) => id === page)?.[1] ||
    EXTRA_LABELS[page] ||
    navItems[0]?.[1] ||
    "Dashboard";
  const home = DEFAULT_PAGE[user.role] || "dashboard";
  const roleBadgeTone = { admin: "red", manager: "blue", employee: "green" }[user.role] || "gray";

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
      <aside className="wb-sidebar flex w-full flex-col justify-between p-4 md:min-h-screen md:w-64">
        <div>
          <div className="flex items-center gap-2.5 px-2 py-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-violet-500 font-bold text-white shadow-md shadow-blue-500/20">
              WB
            </div>
            <div>
              <div className="font-bold leading-tight text-white">WorkBalance</div>
              <div className="text-xs text-slate-400 capitalize">{user.role} Workspace</div>
            </div>
          </div>

          <nav className="mt-6 flex gap-1 overflow-x-auto pb-2 md:block md:space-y-1 md:overflow-visible">
            {navItems.map(([id, label, Icon]) => {
              const active = page === id;
              return (
                <button
                  key={id}
                  onClick={() => setPage(id)}
                  className={
                    "flex shrink-0 items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium transition-colors md:w-full " +
                    (active ? "bg-blue-500/15 text-blue-200 ring-1 ring-blue-400/20" : "text-slate-400 hover:bg-white/5 hover:text-white")
                  }
                >
                  <Icon size={18} className={active ? "text-blue-300" : "text-slate-500"} />
                  <span className="whitespace-nowrap">{label}</span>
                </button>
              );
            })}
          </nav>
        </div>

        <div className="mt-8 space-y-3 border-t border-white/10 pt-4">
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
            onClick={logout}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs font-semibold text-slate-300 transition-colors hover:bg-rose-500/10 hover:text-rose-200"
          >
            <LogOut size={14} />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      <main className="mx-auto min-w-0 max-w-[1600px] flex-1 p-4 sm:p-6 xl:p-8">
        <header className="mb-6 flex flex-wrap items-center justify-between gap-4 border-b border-white/10 pb-4">
          <div className="flex items-center gap-2 text-sm text-slate-400">
            <span>WorkBalance</span>
            <ChevronRight size={14} />
            <span className="font-semibold text-slate-100">{pageName}</span>
          </div>
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <span>Signed in as</span>
            <Badge tone={roleBadgeTone}>{user.role}</Badge>
          </div>
        </header>

        {renderPage()}
      </main>
    </div>
  );
}
