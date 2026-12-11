import React, { useEffect, useMemo, useRef, useState } from "react";
import { Bar as RBar, BarChart, CartesianGrid, Legend, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertTriangle, ArrowDownRight, ArrowRight, Clock3, Gauge, Sparkles, Users } from "lucide-react";
import { api, errText } from "../api";
import { Alert, Badge, Bar, Btn, Card, Loading, Stat, Table, Td } from "../components.jsx";
import "../dashboard.css";

function IntelligenceOrb() {
  const sceneUrl = import.meta.env.VITE_SPLINE_SCENE_URL || "https://prod.spline.design/rwCJpJUzjKHFxION/scene.splinecode";
  const [failed, setFailed] = useState(false);
  const [viewerReady, setViewerReady] = useState(false);
  const [sceneLoaded, setSceneLoaded] = useState(false);
  const viewerRef = useRef(null);
  useEffect(() => {
    let alive = true;
    const timeout = window.setTimeout(() => { if (alive) setFailed(true); }, 10000);
    window.customElements?.whenDefined("spline-viewer").then(() => { window.clearTimeout(timeout); if (alive) setViewerReady(true); });
    return () => { alive = false; window.clearTimeout(timeout); };
  }, []);
  useEffect(() => {
    const viewer = viewerRef.current;
    if (!viewerReady || failed || !viewer) return undefined;
    const timeout = window.setTimeout(() => setFailed(true), 12000);
    const onError = () => { window.clearTimeout(timeout); setFailed(true); };
    const onLoad = () => { window.clearTimeout(timeout); setSceneLoaded(true); };
    viewer?.addEventListener("error", onError);
    viewer.addEventListener("load", onLoad, { once: true });
    return () => {
      window.clearTimeout(timeout);
      viewer.removeEventListener("error", onError);
      viewer.removeEventListener("load", onLoad);
    };
  }, [failed, viewerReady]);
  const loadingOrb = <div className="wb-spline-loading"><div className="wb-orb" aria-label="Loading AI intelligence orb" role="img"><span className="wb-orb-ring wb-orb-ring-a"/><span className="wb-orb-ring wb-orb-ring-b"/><span className="wb-orb-core"/><span className="wb-orb-glow"/></div></div>;
  if (failed) {
    const moveOrb = (event) => { const bounds = event.currentTarget.getBoundingClientRect(); event.currentTarget.style.setProperty("--pointer-x", `${(event.clientX - bounds.left) / bounds.width - 0.5}`); event.currentTarget.style.setProperty("--pointer-y", `${(event.clientY - bounds.top) / bounds.height - 0.5}`); };
    return <div className="wb-orb" onPointerMove={moveOrb} onPointerLeave={(event) => { event.currentTarget.style.setProperty("--pointer-x", 0); event.currentTarget.style.setProperty("--pointer-y", 0); }} aria-label="Animated AI intelligence orb" role="img"><span className="wb-orb-ring wb-orb-ring-a"/><span className="wb-orb-ring wb-orb-ring-b"/><span className="wb-orb-core"/><span className="wb-orb-glow"/></div>;
  }
  return (
    <>
      {viewerReady && <spline-viewer ref={viewerRef} className={`wb-spline${sceneLoaded ? " wb-spline-ready" : ""}`} url={sceneUrl} loading="lazy" aria-label="Interactive WorkBalance AI orb" />}
      {!sceneLoaded && loadingOrb}
    </>
  );
}

function RiskPill({ level }) {
  const tone = level === "High" || level === "Likely delayed" ? "red" : level === "Medium" || level === "At risk" ? "amber" : "green";
  return <Badge tone={tone}>{level}</Badge>;
}

export default function Dashboard({ go, tick }) {
  const [d, setD] = useState(null);
  const [err, setErr] = useState("");
  useEffect(() => { setErr(""); api.get("/dashboard").then((r) => setD(r.data)).catch((e) => setErr(errText(e))); }, [tick]);
  const chart = useMemo(() => (d?.employees || []).map((e) => ({ name: e.name, "Task hours": e.task_hours, "Other commitments": e.other_hours, Capacity: e.capacity })), [d]);

  if (err) return <Alert>{err}</Alert>;
  if (!d) return <div className="dashboard-loading"><Loading text="Loading workforce intelligence…"/><div className="loading-track"/></div>;
  const s = d.summary;
  const activeProjects = d.projects.filter((project) => project.status === "active");
  const recommendations = [];
  if (s.high_risk_count) recommendations.push({ tone: "rose", title: "Review high workload", detail: `${s.high_risk_count} teammate${s.high_risk_count === 1 ? " is" : "s are"} above the healthy workload threshold. Rebalance upcoming assignments.`, action: "Review team", page: "employees" });
  if (s.delayed_tasks) recommendations.push({ tone: "amber", title: "Protect delivery dates", detail: `${s.delayed_tasks} task${s.delayed_tasks === 1 ? " is" : "s are"} predicted at risk of delay. Check estimates and capacity.`, action: "View tasks", page: "tasks" });
  if (s.skill_mismatches) recommendations.push({ tone: "violet", title: "Resolve skill mismatches", detail: `${s.skill_mismatches} assignment${s.skill_mismatches === 1 ? " needs" : "s need"} a skill match to improve delivery confidence.`, action: "Optimize work", page: "agent" });

  return (
    <div className="wb-dashboard space-y-5">
      <section className="wb-hero relative isolate overflow-hidden rounded-3xl border border-white/10 px-6 py-6 text-white sm:px-8 sm:py-8">
        <div className="hero-glow hero-glow-one"/><div className="hero-glow hero-glow-two"/>
        <div className="relative z-10 grid items-center gap-2 md:grid-cols-[minmax(0,1fr)_240px]">
          <div className="max-w-2xl">
            <p className="mb-3 flex items-center gap-2 text-[10px] font-bold uppercase tracking-[0.2em] text-cyan-200"><span className="h-1.5 w-1.5 rounded-full bg-emerald-400"/>Workforce intelligence</p>
            <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">A clearer view of work.</h1>
            <p className="mt-2 max-w-xl text-sm leading-relaxed text-slate-300">Understand team capacity, delivery risks, and project progress at a glance.</p>
            <div className="mt-5 flex flex-wrap items-center gap-3"><Btn onClick={() => go("agent")}><Sparkles size={16}/>Analyze &amp; optimize<ArrowRight size={15}/></Btn><span className="text-[11px] text-slate-400">Signals are based on current workload data</span></div>
          </div>
          <div className="orb-stage hidden md:block"><IntelligenceOrb/></div>
        </div>
      </section>

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Workforce key metrics">
        <Stat label="Employees" value={s.employees} sub={`${s.open_tasks} open tasks · ${s.total_task_hours}h assigned`} icon={Users}/>
        <Stat label="High-risk employees" value={s.high_risk_count} sub={s.high_risk_employees.join(", ") || "No elevated risk detected"} tone={s.high_risk_count ? "red" : "green"} icon={AlertTriangle}/>
        <Stat label="Predicted delays" value={s.delayed_tasks} sub={`${s.high_delay_risk_tasks} high delay risk`} tone={s.delayed_tasks ? "amber" : "green"} icon={Clock3}/>
        <Stat label="Avg. utilization" value={`${s.avg_utilization}%`} sub={`Peak ${s.max_utilization}% · spread ±${s.util_std}`} icon={Gauge}/>
      </section>

      {recommendations.length > 0 && <section className="recommendation-panel rounded-2xl border border-violet-400/20 p-4 sm:p-5"><div className="mb-3 flex items-center gap-2"><span className="recommendation-icon"><Sparkles size={15}/></span><div><h2 className="text-sm font-semibold text-slate-100">AI recommendations</h2><p className="text-xs text-slate-400">Priority actions based on current operating signals</p></div></div><div className="grid gap-2 lg:grid-cols-3">{recommendations.map((item) => <article key={item.title} className={`recommendation-item ${item.tone}`}><div><h3 className="text-sm font-semibold text-slate-100">{item.title}</h3><p className="mt-1 text-xs leading-relaxed text-slate-400">{item.detail}</p></div><button onClick={() => go(item.page)} className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-slate-200 hover:text-white">{item.action}<ArrowRight size={13}/></button></article>)}</div></section>}

      {s.skill_mismatches > 0 && <Alert tone="amber">{s.skill_mismatches} task(s) are assigned to someone without the required skill.</Alert>}

      <section className="grid gap-5 xl:grid-cols-[1.04fr_.96fr]">
        <Card title="Workload distribution" action={<span className="chart-caption">Hours by team member</span>} className="wb-card">
          {chart.length ? <div className="h-72 w-full"><ResponsiveContainer><BarChart data={chart} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}><CartesianGrid strokeDasharray="3 3" stroke="#263449" vertical={false}/><XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 11 }} axisLine={false} tickLine={false} tickMargin={10}/><YAxis tick={{ fill: "#64748b", fontSize: 11 }} axisLine={false} tickLine={false}/><Tooltip contentStyle={{ background: "#111c2e", border: "1px solid #29384d", borderRadius: 12, color: "#e2e8f0" }} cursor={{ fill: "rgba(148,163,184,.06)" }}/><Legend wrapperStyle={{ color: "#94a3b8", fontSize: 11, paddingTop: 12 }}/><RBar dataKey="Other commitments" stackId="hours" fill="#64748b" radius={[0,0,0,0]} animationDuration={700}/><RBar dataKey="Task hours" stackId="hours" fill="#6486ff" radius={[5,5,0,0]} animationDuration={850}/><ReferenceLine y={40} stroke="#fb7185" strokeDasharray="5 5" label={{ value: "40h reference", fill: "#fda4af", fontSize: 10, position: "insideTopRight" }}/></BarChart></ResponsiveContainer></div> : <div className="empty-state"><Users size={22}/><p>No employee workload data yet.</p><button onClick={() => go("employees")}>Add employees<ArrowRight size={13}/></button></div>}
        </Card>
        <Card title="Team workload risk" action={<span className="chart-caption">Utilization and status</span>} className="wb-card">
          {d.employees.length ? <Table head={["Employee", "Assigned / cap.", "Utilization", "Risk", "Status"]}>{d.employees.map((e) => <tr key={e.id}><Td className="font-semibold text-slate-100">{e.name}</Td><Td>{e.assigned_hours}h / {e.capacity}h</Td><Td><Bar value={e.utilization}/></Td><Td><RiskPill level={e.risk_level}/><span className="ml-1.5 text-xs text-slate-500">{e.risk_score}</span></Td><Td><Badge>{e.status}</Badge></Td></tr>)}</Table> : <div className="empty-state"><Gauge size={22}/><p>Risk insights appear once employees are added.</p><button onClick={() => go("employees")}>Add employees<ArrowRight size={13}/></button></div>}
        </Card>
      </section>

      <Card title="Ongoing project progress" action={<span className="chart-caption">{activeProjects.length} active</span>} className="wb-card">
        {activeProjects.length ? <div className="grid gap-3 md:grid-cols-2">{activeProjects.map((project) => <div key={project.id} className="project-tile"><div className="flex items-center justify-between gap-2"><b className="text-sm text-slate-100">{project.name}</b><span className="text-xs font-semibold text-slate-300">{project.progress}%</span></div><div className="mt-3 h-1.5 rounded-full bg-slate-700"><div className="h-1.5 rounded-full bg-gradient-to-r from-blue-500 to-cyan-400 transition-all duration-700" style={{ width: `${project.progress}%` }}/></div><p className="mt-2 text-xs text-slate-400">{project.pending_tasks} pending · {project.completed_tasks} completed</p></div>)}</div> : <div className="empty-state"><p>No active projects yet.</p><button onClick={() => go("projects")}>Create a project<ArrowRight size={13}/></button></div>}
      </Card>

      <Card title="Task delay risk" action={<span className="chart-caption">Transparent rules-based indicators</span>} className="wb-card">
        {d.tasks.length ? <><Table head={["Task", "Assignee", "Skill", "Hours", "Est. finish", "Deadline", "Delay risk", "Status"]}>{d.tasks.map((t) => <tr key={t.id}><Td className="font-semibold text-slate-100">{t.name}</Td><Td>{t.assignee_name}</Td><Td>{t.skill} {!t.skill_match && <Badge tone="red">mismatch</Badge>}</Td><Td>{t.hours}h</Td><Td>{t.est_days ?? "–"} d</Td><Td>{t.deadline_days} d</Td><Td><RiskPill level={t.delay_level}/><span className="ml-1.5 text-xs text-slate-500">{t.delay_risk_score}</span></Td><Td><Badge>{t.status}</Badge></Td></tr>)}</Table><p className="mt-3 text-xs text-slate-500">Scores consider deadline vs. estimated finish time, utilization, and skill match. They are rule-based indicators, not a trained prediction model.</p></> : <div className="empty-state"><p>No open tasks to assess.</p><button onClick={() => go("tasks")}>Create a task<ArrowRight size={13}/></button></div>}
      </Card>
      {s.high_risk_count === 0 && s.delayed_tasks === 0 && !s.skill_mismatches && <p className="flex items-center gap-2 px-1 text-xs text-emerald-300"><ArrowDownRight size={14}/>No elevated workload or delivery signals in the current data.</p>}
    </div>
  );
}
