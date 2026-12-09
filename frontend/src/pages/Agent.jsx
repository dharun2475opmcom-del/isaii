import React, { useEffect, useState } from "react";
import { Bar as RBar, BarChart, CartesianGrid, Legend, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ArrowRight, Bot, Check, CheckCircle2, Pencil, Play, Sparkles, X } from "lucide-react";
import { api, errText } from "../api";
import { Alert, Badge, Bar, Btn, Card, Loading, Table, Td, inputCls } from "../components.jsx";

const STEPS = ["Analyze Workforce", "Detect Risks", "Optimize Tasks", "Compare Strategies", "Gemini Explanation", "Manager Approval", "Update Assignments", "Track Results"];
const COLORS = { current: "#94a3b8", minimum: "#60a5fa", balanced: "#1d4ed8" };

function Stepper({ p }) {
  const done = !p ? 0 : p.status === "pending" ? 5 : p.status === "rejected" ? 6 : 7;
  return (
    <ol className="flex flex-wrap gap-2">
      {STEPS.map((s, i) => {
        const ok = i < done, active = i === done;
        return (
          <li key={s} className={`flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-semibold ${ok ? "border-emerald-200 bg-emerald-50 text-emerald-700" : active ? "border-blue-300 bg-blue-50 text-blue-700" : "border-slate-200 bg-white text-slate-400"}`}>
            <span className={`flex h-5 w-5 items-center justify-center rounded-full text-[10px] ${ok ? "bg-emerald-600 text-white" : active ? "bg-blue-600 text-white" : "bg-slate-200"}`}>{ok ? <Check size={12} /> : i + 1}</span>{s}
          </li>
        );
      })}
    </ol>
  );
}

const Metric = ({ label, value, bad }) => (
  <div className="rounded-lg bg-slate-50 px-3 py-2"><p className="text-[11px] uppercase text-slate-500">{label}</p><p className={`text-lg font-bold ${bad ? "text-red-600" : "text-slate-900"}`}>{value}</p></div>
);

function StrategyCard({ s, recommended, selected, onSelect, disabled, projectName }) {
  const m = s.metrics;
  return (
    <div onClick={() => !disabled && onSelect(s.key)} className={`cursor-pointer rounded-xl border-2 bg-white p-4 transition ${selected ? "border-blue-600 shadow-md" : "border-slate-200 hover:border-slate-300"}`}>
      <div className="mb-1 flex items-center justify-between gap-2">
        <h4 className="font-bold text-slate-900">{s.name}</h4>
        {recommended && <Badge tone="blue">Recommended</Badge>}
      </div>
      <p className="mb-3 text-xs text-slate-500">{s.description}</p>
      <div className="grid grid-cols-3 gap-2">
        <Metric label="Overloaded" value={m.overloaded} bad={m.overloaded > 0} />
        <Metric label="Delayed tasks" value={m.delayed_tasks} bad={m.delayed_tasks > 0} />
        <Metric label="Skill mismatch" value={m.skill_mismatches} bad={m.skill_mismatches > 0} />
        <Metric label="Max util" value={`${m.max_utilization}%`} bad={m.max_utilization > 100} />
        <Metric label="Spread (σ)" value={m.util_std} />
        <Metric label="Task moves" value={m.moves} />
      </div>
      <div className="mt-3 space-y-1 text-sm">
        {s.moves.length === 0 ? <p className="text-slate-400">No changes</p> : s.moves.map((mv) => (
          <p key={mv.task_id} className="flex flex-wrap items-center gap-1.5 text-slate-700"><b>{mv.task}</b><span className="text-xs text-slate-500">· {projectName(mv.project_id)}</span> ({mv.hours}h) {mv.from_name} <ArrowRight size={14} className="text-blue-600" /> <b>{mv.to_name}</b></p>
        ))}
      </div>
      <p className="mt-3 text-[11px] text-slate-400">Projected · composite score {m.score} (lower is better)</p>
    </div>
  );
}

export default function Agent({ go, tick, refresh }) {
  const [p, setP] = useState(undefined);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [sel, setSel] = useState(null);
  const [modify, setModify] = useState(false);
  const [over, setOver] = useState({});
  const [note, setNote] = useState("");
  const [prev, setPrev] = useState(null);
  const [result, setResult] = useState(null);

  useEffect(() => { api.get("/agent/proposal").then((r) => { setP(r.data); setSel(r.data?.recommended); }).catch((e) => setErr(errText(e))); }, [tick]);

  const run = async () => {
    setBusy(true); setErr(""); setResult(null); setModify(false); setPrev(null); setOver({}); setNote("");
    try { const r = await api.post("/agent/run"); setP(r.data); setSel(r.data.recommended); } catch (e) { setErr(errText(e)); }
    setBusy(false);
  };
  const decide = async (kind) => {
    setBusy(true); setErr("");
    try {
      const body = { strategy: sel, overrides: kind === "modify" ? over : {}, note };
      const r = await api.post(`/agent/${kind}`, body);
      setResult(r.data); setModify(false);
      const pr = await api.get("/agent/proposal"); setP(pr.data); refresh();
    } catch (e) { setErr(errText(e)); }
    setBusy(false);
  };
  const doPreview = async () => {
    setErr("");
    try { const r = await api.post("/agent/preview", { strategy: sel, overrides: over }); setPrev(r.data); } catch (e) { setPrev(null); setErr(errText(e)); }
  };

  if (p === undefined) return <Loading />;
  const pending = p?.status === "pending";
  const strat = p?.strategies.find((s) => s.key === sel);
  const projectName = (id) => p?.projects?.find((project) => project.id === id)?.name || "Project";
  const chart = p ? p.analysis.employees.map((e, i) => ({ name: e.name, ...Object.fromEntries(p.strategies.map((s) => [s.name, s.utilization[i].utilization])) })) : [];
  const ex = p?.explanation;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><h1 className="text-2xl font-bold text-slate-900">WorkBalance AI Agent</h1><p className="text-sm text-slate-500">The agent optimizes pending work across all active projects; completed projects are excluded.</p></div>
        <Btn onClick={run} disabled={busy}><Play size={16} />{busy ? "Working…" : p ? "Re-run analysis" : "Analyze Workforce"}</Btn>
      </div>
      <Stepper p={p} />
      {err && <Alert>{err}</Alert>}
      {!p && <Card><p className="py-6 text-center text-sm text-slate-500"><Bot className="mx-auto mb-2 text-blue-600" />Click <b>Analyze Workforce</b> to run risk analysis, optimization and the AI explanation. Nothing is assigned until you approve.</p></Card>}

      {p && <>
        <div className="grid gap-6 xl:grid-cols-2">
          <Card title="Detected risks (current allocation)">
            <div className="space-y-2 text-sm">
              {p.analysis.employees.filter((e) => e.risk_level !== "Low" || e.status === "Underutilized").map((e) => (
                <div key={e.id} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2">
                  <span><b>{e.name}</b> – {e.assigned_hours}h / {e.capacity}h {e.overload_hours > 0 && <span className="text-red-600">(+{e.overload_hours}h over)</span>}</span><Badge>{e.status}</Badge>
                </div>
              ))}
              {p.analysis.tasks.filter((t) => t.delay_level !== "Low" || !t.skill_match).map((t) => (
                <div key={t.id} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2">
                  <span><b>{t.name}</b> <span className="text-xs text-slate-500">· {projectName(t.project_id)}</span> ({t.assignee_name}) – est. {t.est_days}d vs {t.deadline_days}d {!t.skill_match && <Badge tone="red">skill mismatch</Badge>}</span><Badge>{t.status}</Badge>
                </div>
              ))}
            </div>
          </Card>
          <Card title="Skill & capacity matching (who can take each task)">
            <Table head={["Task", "Eligible (skill + room)", "Skill but no room"]}>
              {p.matching.map((m) => (
                <tr key={m.task_id}>
                  <Td className="font-semibold">{m.task}<div className="text-xs font-normal text-slate-400">{projectName(m.project_id)} · {m.skill} · {m.hours}h</div></Td>
                  <Td>{m.candidates.filter((c) => c.fits).map((c) => <span key={c.employee_id} className="mr-1"><Badge tone="green">{c.name}{c.current ? " (current)" : ""} · {c.free_hours}h free</Badge></span>)}{!m.candidates.some((c) => c.fits) && <span className="text-red-600">none</span>}</Td>
                  <Td>{m.candidates.filter((c) => c.skill_match && !c.fits).map((c) => <span key={c.employee_id} className="mr-1"><Badge tone="amber">{c.name} · {c.free_hours}h</Badge></span>)}</Td>
                </tr>
              ))}
            </Table>
          </Card>
        </div>

        <Card title="Strategy comparison (projected – nothing applied yet)">
          <div className="grid gap-4 lg:grid-cols-3">
            {p.strategies.map((s) => <StrategyCard key={s.key} s={s} recommended={s.key === p.recommended} selected={sel === s.key} onSelect={setSel} disabled={!pending} projectName={projectName} />)}
          </div>
          <div className="mt-6 h-64">
            <ResponsiveContainer>
              <BarChart data={chart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" /><XAxis dataKey="name" /><YAxis unit="%" /><Tooltip /><Legend />
                {p.strategies.map((s) => <RBar key={s.key} dataKey={s.name} fill={COLORS[s.key]} />)}
                <ReferenceLine y={100} stroke="#dc2626" strokeDasharray="5 5" />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="text-center text-xs text-slate-500">Projected utilization per employee under each strategy (red line = 100% capacity)</p>
        </Card>

        <Card title="AI explanation" action={<Badge tone={p.explanation_source === "gemini" ? "green" : "amber"}>{p.explanation_source === "gemini" ? "Gemini" : "Fallback (template)"}</Badge>}>
          <div className="space-y-4 text-sm text-slate-700">
            <p className="flex gap-2"><Sparkles size={16} className="mt-0.5 shrink-0 text-blue-600" />{ex.summary}</p>
            <div><p className="mb-1 font-semibold text-slate-900">Problems found</p><ul className="list-disc space-y-1 pl-5">{ex.problems.map((x, i) => <li key={i}>{x}</li>)}</ul></div>
            <div><p className="mb-1 font-semibold text-slate-900">Strategy comparison</p><ul className="space-y-1">{ex.comparison.map((c, i) => <li key={i}><b>{c.strategy}:</b> {c.assessment}</li>)}</ul></div>
            <Alert tone="blue"><b>Recommendation:</b> {ex.recommendation}</Alert>
            <ul className="list-disc space-y-1 pl-5 text-xs text-slate-500">{ex.caveats.map((x, i) => <li key={i}>{x}</li>)}</ul>
          </div>
        </Card>

        <Card title="Manager decision">
          {pending ? (
            <div className="space-y-4">
              <p className="text-sm text-slate-600">Selected strategy: <b>{strat.name}</b>. Assignments change only when you approve or submit a valid modification.</p>
              <div className="flex flex-wrap gap-2">
                <Btn variant="green" disabled={busy} onClick={() => decide("approve")}><CheckCircle2 size={16} /> Approve</Btn>
                <Btn variant="amber" disabled={busy} onClick={() => { setModify(!modify); setPrev(null); }}><Pencil size={16} /> Modify</Btn>
                <Btn variant="red" disabled={busy} onClick={() => decide("reject")}><X size={16} /> Reject</Btn>
              </div>
              {modify && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
                  <p className="mb-3 text-sm font-semibold text-amber-900">Adjust assignments (only employees with the required skill are offered; capacity is validated)</p>
                  <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
                    {p.matching.map((m) => {
                      const base = strat.assignments[m.task_id];
                      return (
                        <label key={m.task_id} className="text-xs font-medium text-slate-700">{m.task} · {projectName(m.project_id)} ({m.skill}, {m.hours}h)
                          <select className={`${inputCls} mt-1`} value={over[m.task_id] ?? base} onChange={(e) => { setOver({ ...over, [m.task_id]: e.target.value }); setPrev(null); }}>
                            {m.candidates.filter((c) => c.skill_match || c.employee_id === base).map((c) => <option key={c.employee_id} value={c.employee_id}>{c.name}</option>)}
                          </select>
                        </label>
                      );
                    })}
                  </div>
                  <div className="mt-3">
                    <label className="text-xs font-medium text-slate-700">
                      Reason for modification (required for managers)
                      <input
                        className={`${inputCls} mt-1 bg-white`}
                        value={note}
                        onChange={(e) => setNote(e.target.value)}
                        placeholder="e.g. Balancing sprint deadlines across senior engineers"
                      />
                    </label>
                  </div>
                  <div className="mt-3 flex gap-2"><Btn variant="ghost" onClick={doPreview}>Validate &amp; preview</Btn><Btn disabled={busy} onClick={() => decide("modify")}>Apply modified plan</Btn></div>
                  {prev && <p className="mt-3 text-sm text-slate-700">Valid. Projected: {prev.metrics.overloaded} overloaded, {prev.metrics.delayed_tasks} delayed, max utilization {prev.metrics.max_utilization}%, {prev.metrics.moves} move(s).</p>}
                </div>
              )}
            </div>
          ) : (
            <Alert tone={p.status === "rejected" ? "amber" : "green"}>
              Proposal <b>{p.status}</b>. {p.status === "rejected" ? "No assignments were changed." : "Assignments were updated."}
              {result && result.moves?.length > 0 && <ul className="mt-2 list-disc pl-5">{result.moves.map((m) => <li key={m.task_id}>{m.task}: {m.from_name} → {m.to_name}</li>)}</ul>}
              {result && result.emails?.length > 0 && <p className="mt-2 text-xs">Email notifications triggered for {result.emails.length} assigned task(s).</p>}
              <div className="mt-3 flex flex-wrap gap-2"><Btn variant="ghost" onClick={() => go("feedback")}>Track results →</Btn><Btn variant="ghost" onClick={() => go("emails")}>View emails →</Btn></div>
            </Alert>
          )}
        </Card>
      </>}
    </div>
  );
}
