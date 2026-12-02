import React, { useEffect, useState } from "react";
import { Bar as RBar, BarChart, CartesianGrid, Legend, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, errText } from "../api";
import { Alert, Badge, Card, Loading, Table, Td } from "../components.jsx";

const ROWS = [
  ["overloaded", "Overloaded employees"], ["delayed_tasks", "Predicted delayed tasks"], ["skill_mismatches", "Skill mismatches"],
  ["max_utilization", "Max utilization (%)"], ["util_std", "Utilization spread (σ)"], ["avg_delay_risk", "Avg delay-risk score"],
];

export default function Feedback({ tick }) {
  const [f, setF] = useState(null);
  const [err, setErr] = useState("");
  useEffect(() => { api.get("/feedback").then((r) => setF(r.data)).catch((e) => setErr(errText(e))); }, [tick]);
  if (err) return <Alert>{err}</Alert>;
  if (!f) return <Loading />;

  const last = f.history.find((h) => h.decision !== "rejected");
  const delta = (a, b) => { const d = Math.round((b - a) * 10) / 10; return d === 0 ? <span className="text-slate-400">–</span> : <span className={d < 0 ? "font-semibold text-emerald-600" : "font-semibold text-red-600"}>{d > 0 ? "+" : ""}{d}</span>; };

  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold text-slate-900">Feedback &amp; Results</h1>
        <p className="text-sm text-slate-500">Before vs. after. <b>Projected</b> = the agent's estimate when you decided. <b>Actual</b> = recalculated from the live assignments (rule-based, not real delivery data) – see recorded outcomes below for real results.</p></div>

      {!last ? <Alert tone="blue">No approved plan yet. Run the AI Agent and approve or modify a strategy to see before/after results here.</Alert> : <>
        <Card title={`Latest decision: ${last.decision} (${last.strategy}) · ${last.decided_at.replace("T", " ")}`}>
          <Table head={["Metric", "Before", "Projected (agent estimate)", "Actual (recalculated)", "Change (actual vs before)"]}>
            {ROWS.map(([k, label]) => (
              <tr key={k}><Td className="font-semibold">{label}</Td><Td>{last.before.summary[k]}</Td><Td>{last.projected.summary[k]}</Td><Td>{last.actual.summary[k]}</Td><Td>{delta(last.before.summary[k], last.actual.summary[k])}</Td></tr>
            ))}
          </Table>
          {last.decision === "modified" && <p className="mt-3 text-xs text-amber-700">You modified the agent's plan, so Actual can differ from Projected.</p>}
          <div className="mt-6 h-64">
            <ResponsiveContainer>
              <BarChart data={last.before.utilization.map((u) => ({
                name: u.name,
                Before: u.utilization,
                Projected: last.projected?.utilization?.find((x) => x.name === u.name)?.utilization ?? 0,
                Actual: last.actual?.utilization?.find((x) => x.name === u.name)?.utilization ?? 0,
              }))}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" /><XAxis dataKey="name" /><YAxis unit="%" /><Tooltip /><Legend />
                <RBar dataKey="Before" fill="#94a3b8" /><RBar dataKey="Projected" fill="#93c5fd" /><RBar dataKey="Actual" fill="#1d4ed8" />
                <ReferenceLine y={100} stroke="#dc2626" strokeDasharray="5 5" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </>}

      <Card title="Decision log">
        {f.history.length === 0 ? <p className="text-sm text-slate-500">No decisions yet.</p> :
          <Table head={["Time", "Decision", "Strategy", "Changes applied"]}>
            {f.history.map((h) => (
              <tr key={h.id}><Td>{h.decided_at.replace("T", " ")}</Td><Td><Badge tone={h.decision === "rejected" ? "red" : h.decision === "modified" ? "amber" : h.decision === "auto_assigned" ? "blue" : "green"}>{h.decision}</Badge></Td><Td>{h.strategy || "–"}</Td>
                <Td>{h.moves.length ? h.moves.map((m) => `${m.task}: ${m.from_name} → ${m.to_name}`).join("; ") : "none"}</Td></tr>
            ))}
          </Table>}
      </Card>

      <Card title="Recorded delivery outcomes (real results, entered on the Tasks page)">
        {f.outcomes.length === 0 ? <p className="text-sm text-slate-500">No completed tasks recorded yet. Use the ✔ button on the Tasks page to log actual days and hours.</p> :
          <Table head={["Task", "Assignee", "Est. hours", "Actual hours", "Deadline", "Actual days", "On time"]}>
            {f.outcomes.map((o, i) => (
              <tr key={i}><Td className="font-semibold">{o.task}</Td><Td>{o.assignee}</Td><Td>{o.estimated_hours}</Td><Td>{o.actual_hours}</Td><Td>{o.deadline_days}d</Td><Td>{o.actual_days}d</Td><Td><Badge tone={o.on_time ? "green" : "red"}>{o.on_time ? "Yes" : "Late"}</Badge></Td></tr>
            ))}
          </Table>}
      </Card>
    </div>
  );
}
