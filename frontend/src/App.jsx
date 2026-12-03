import React, { useEffect, useState } from "react";
import { LayoutDashboard, Users, ListChecks, Bot, LineChart, Mail, Scale, RotateCcw, Briefcase, ChevronRight } from "lucide-react";
import { api } from "./api";
import { Badge } from "./components.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Employees from "./pages/Employees.jsx";
import Tasks from "./pages/Tasks.jsx";
import Agent from "./pages/Agent.jsx";
import Feedback from "./pages/Feedback.jsx";
import Emails from "./pages/Emails.jsx";
import Projects from "./pages/Projects.jsx";

const NAV = [
  ["dashboard", "Dashboard", LayoutDashboard], ["projects", "Projects", Briefcase], ["employees", "Employees", Users], ["tasks", "Tasks", ListChecks],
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
  const pageName = NAV.find(([id]) => id === page)?.[1] || "Dashboard";

  return (
    <div className="min-h-screen bg-slate-50 text-slate-800 md:flex">
      <aside className="bg-slate-950 text-slate-200 md:fixed md:inset-y-0 md:flex md:w-64 md:flex-col">
        <div className="flex items-center gap-3 px-5 py-5">
          <div className="rounded-xl bg-gradient-to-br from-blue-400 to-indigo-600 p-2.5 shadow-lg shadow-blue-950/40"><Scale size={20} className="text-white" /></div>
          <div><p className="text-lg font-bold leading-tight tracking-tight text-white">WorkBalance</p><p className="mt-0.5 text-[11px] text-slate-400">AI workforce optimization</p></div>
        </div>
        <div className="hidden px-5 pb-3 pt-5 text-[10px] font-bold uppercase tracking-[0.18em] text-slate-500 md:block">Workspace</div>
        <nav aria-label="Main navigation" className="flex gap-2 overflow-x-auto px-4 pb-4 md:block md:flex-1 md:space-y-1.5 md:px-3">
          {NAV.map(([id, label, Icon]) => (
            <button key={id} onClick={() => setPage(id)} aria-current={page === id ? "page" : undefined}
              className={`group flex w-auto shrink-0 items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors md:w-full ${page === id ? "bg-blue-500/15 text-blue-200 ring-1 ring-inset ring-blue-400/20" : "text-slate-400 hover:bg-white/5 hover:text-white"}`}>
              <Icon size={18} className={page === id ? "text-blue-300" : "text-slate-500 group-hover:text-slate-300"} /> {label}
              {page === id && <ChevronRight size={15} className="ml-auto hidden text-blue-300 md:block" />}
            </button>
          ))}
        </nav>
        <div className="hidden border-t border-white/10 px-4 py-5 md:block">
          <p className="mb-3 px-1 text-[10px] font-bold uppercase tracking-[0.18em] text-slate-500">System status</p>
          <div className="space-y-2 rounded-xl bg-white/[0.04] p-3 text-xs">
            <div className="flex items-center justify-between text-slate-400"><span>API</span><Badge tone={health?.status === "ok" ? "green" : health?.status === "down" ? "red" : "gray"}>{health?.status === "ok" ? "online" : health?.status === "down" ? "offline" : "checking"}</Badge></div>
            <div className="flex items-center justify-between text-slate-400"><span>AI explanation</span><Badge tone={health?.gemini_configured ? "green" : "amber"}>{health?.status === "ok" ? health.gemini_configured ? "Gemini" : "fallback" : "—"}</Badge></div>
            <div className="flex items-center justify-between text-slate-400"><span>Email</span><Badge tone={health?.smtp_configured ? "green" : "amber"}>{health?.status === "ok" ? health.smtp_configured ? "SMTP live" : "outbox" : "—"}</Badge></div>
          </div>
          <button onClick={reset} className="mt-4 flex w-full items-center gap-2 rounded-lg px-2 py-2 text-xs font-medium text-slate-500 transition hover:bg-white/5 hover:text-slate-200"><RotateCcw size={14} /> Reset sample data</button>
        </div>
      </aside>
      <div className="min-w-0 flex-1 md:ml-64">
        <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/85 backdrop-blur-xl">
          <div className="mx-auto flex h-14 max-w-[1600px] items-center justify-between px-4 sm:px-6 lg:px-8">
            <div className="flex items-center gap-2 text-sm">
              <span className="font-medium text-slate-400">Workspace</span><ChevronRight size={14} className="text-slate-300" />
              <span className="font-semibold text-slate-800">{pageName}</span>
            </div>
            <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
              <span className={`h-2 w-2 rounded-full ${health?.status === "ok" ? "bg-emerald-500" : health?.status === "down" ? "bg-red-500" : "bg-amber-400"}`} />
              {health?.status === "ok" ? "System operational" : health?.status === "down" ? "API offline" : "Connecting"}
            </div>
          </div>
        </header>
        <main className="mx-auto max-w-[1600px] px-4 py-6 sm:px-6 sm:py-8 lg:px-8">
          {page === "dashboard" && <Dashboard {...props} />}
          {page === "employees" && <Employees {...props} />}
          {page === "projects" && <Projects {...props} />}
          {page === "tasks" && <Tasks {...props} />}
          {page === "agent" && <Agent {...props} />}
          {page === "emails" && <Emails {...props} />}
          {page === "feedback" && <Feedback {...props} />}
        </main>
      </div>
    </div>
  );
}
