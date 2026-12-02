import React, { useEffect, useState } from "react";
import { LayoutDashboard, Users, ListChecks, Bot, LineChart, Mail, Scale, RotateCcw } from "lucide-react";
import { api } from "./api";
import { Badge } from "./components.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Employees from "./pages/Employees.jsx";
import Tasks from "./pages/Tasks.jsx";
import Agent from "./pages/Agent.jsx";
import Feedback from "./pages/Feedback.jsx";
import Emails from "./pages/Emails.jsx";

const NAV = [
  ["dashboard", "Dashboard", LayoutDashboard], ["employees", "Employees", Users], ["tasks", "Tasks", ListChecks],
  ["agent", "AI Agent", Bot], ["emails", "Emails", Mail], ["feedback", "Feedback", LineChart],
];

export default function App() {
  const [page, setPage] = useState("dashboard");
  const [health, setHealth] = useState(null);
  const [tick, setTick] = useState(0); // bump to force pages to reload data
  const refresh = () => setTick((t) => t + 1);

  useEffect(() => { api.get("/health").then((r) => setHealth(r.data)).catch(() => setHealth({ status: "down" })); }, []);

  const reset = async () => {
    if (!confirm("Reset all data to the sample dataset?")) return;
    await api.post("/reset");
    refresh();
  };
  const props = { go: setPage, tick, refresh };

  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <aside className="bg-navy-900 text-slate-200 md:fixed md:inset-y-0 md:w-60">
        <div className="flex items-center gap-2 px-5 py-5">
          <div className="rounded-lg bg-blue-600 p-2"><Scale size={20} className="text-white" /></div>
          <div><p className="text-lg font-bold leading-tight text-white">WorkBalance</p><p className="text-[11px] text-slate-400">AI Workforce Optimization</p></div>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-3 pb-3 md:block md:space-y-1">
          {NAV.map(([id, label, Icon]) => (
            <button key={id} onClick={() => setPage(id)}
              className={`flex w-full items-center gap-3 whitespace-nowrap rounded-lg px-3 py-2.5 text-sm font-medium transition ${page === id ? "bg-blue-600 text-white" : "text-slate-300 hover:bg-navy-700"}`}>
              <Icon size={18} /> {label}
            </button>
          ))}
        </nav>
        <div className="hidden px-5 pt-6 text-xs text-slate-400 md:block">
          <p className="mb-1 font-semibold uppercase tracking-wide">System</p>
          <p>API: {health ? <Badge tone={health.status === "ok" ? "green" : "red"}>{health.status === "ok" ? "online" : "offline"}</Badge> : "…"}</p>
          <p className="mt-1">Database: {health?.status === "ok" ? <Badge tone="blue">{health.database || "sqlite"}</Badge> : "…"}</p>
          <p className="mt-1">Gemini: {health?.status === "ok" ? <Badge tone={health.gemini_configured ? "green" : "amber"}>{health.gemini_configured ? "configured" : "fallback mode"}</Badge> : "…"}</p>
          <p className="mt-1">Email: {health?.status === "ok" ? <Badge tone={health.smtp_configured ? "green" : "amber"}>{health.smtp_configured ? "SMTP live" : "outbox mode"}</Badge> : "…"}</p>
          <button onClick={reset} className="mt-5 flex items-center gap-2 text-slate-400 hover:text-white"><RotateCcw size={14} /> Reset sample data</button>
        </div>
      </aside>
      <main className="flex-1 p-4 md:ml-60 md:p-8">
        {page === "dashboard" && <Dashboard {...props} />}
        {page === "employees" && <Employees {...props} />}
        {page === "tasks" && <Tasks {...props} />}
        {page === "agent" && <Agent {...props} />}
        {page === "emails" && <Emails {...props} />}
        {page === "feedback" && <Feedback {...props} />}
      </main>
    </div>
  );
}
