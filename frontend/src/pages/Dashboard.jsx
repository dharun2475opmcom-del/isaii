import React, { useEffect, useState } from "react";
import { Bar as RBar, BarChart, CartesianGrid, Legend, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertTriangle, Bot, Clock, Gauge, Users } from "lucide-react";
import { api, errText } from "../api";
import { Alert, Badge, Bar, Btn, Card, Loading, Stat, Table, Td } from "../components.jsx";

export default function Dashboard({ go, tick }) {
  const [d, setD] = useState(null);
  const [err, setErr] = useState("");
  useEffect(() => { api.get("/dashboard").then((r) => setD(r.data)).catch((e) => setErr(errText(e))); }, [tick]);

  if (err) return <Alert>{err}</Alert>;
  if (!d) return <Loading />;
  const s = d.summary;
  const chart = d.employees.map((e) => ({ name: e.name, "Task hours": e.task_hours, "Other commitments": e.other_hours, Capacity: e.capacity }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><h1 className="text-2xl font-bold text-slate-900">Workforce Dashboard</h1><p className="text-sm text-slate-500">Live view of workload, risk and delivery outlook (rule-based indicators).</p></div>
        <Btn onClick={() => go("agent")}><Bot size={16} /> Analyze &amp; Optimize</Btn>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Employees" value={s.employees} sub={`${s.open_tasks} open tasks · ${s.total_task_hours}h`} icon={Users} />
        <Stat label="High-risk employees" value={s.high_risk_count} sub={s.high_risk_employees.join(", ") || "None"} tone={s.high_risk_count ? "red" : "green"} icon={AlertTriangle} />
        <Stat label="Delayed tasks (predicted)" value={s.delayed_tasks} sub={`${s.high_delay_risk_tasks} high delay risk`} tone={s.delayed_tasks ? "amber" : "green"} icon={Clock} />
        <Stat label="Avg utilization" value={`${s.avg_utilization}%`} sub={`max ${s.max_utilization}% · spread ±${s.util_std}`} icon={Gauge} />
      </div>
      {s.skill_mismatches > 0 && <Alert tone="amber">{s.skill_mismatches} task(s) are assigned to someone without the required skill.</Alert>}

      <div className="grid gap-6 xl:grid-cols-2">
        <Card title="Workload distribution (hours vs capacity)">
          <div className="h-72">
            <ResponsiveContainer>
              <BarChart data={chart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" /><XAxis dataKey="name" /><YAxis /><Tooltip /><Legend />
                <RBar dataKey="Other commitments" stackId="a" fill="#94a3b8" />
                <RBar dataKey="Task hours" stackId="a" fill="#2563eb" />
                <ReferenceLine y={40} stroke="#dc2626" strokeDasharray="5 5" label={{ value: "Capacity 40h", fill: "#dc2626", fontSize: 11, position: "insideTopRight" }} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card title="Employee workload risk">
          <Table head={["Employee", "Assigned / Cap", "Utilization", "Risk", "Status"]}>
            {d.employees.map((e) => (
              <tr key={e.id}>
                <Td className="font-semibold">{e.name}</Td><Td>{e.assigned_hours}h / {e.capacity}h</Td>
                <Td><Bar value={e.utilization} /></Td><Td><Badge>{e.risk_level}</Badge> <span className="text-xs text-slate-400">{e.risk_score}</span></Td><Td><Badge>{e.status}</Badge></Td>
              </tr>
            ))}
          </Table>
        </Card>
      </div>

      <Card title="Task delay risk">
        <Table head={["Task", "Assignee", "Skill", "Hours", "Est. finish", "Deadline", "Delay risk", "Status"]}>
          {d.tasks.map((t) => (
            <tr key={t.id}>
              <Td className="font-semibold">{t.name}</Td><Td>{t.assignee_name}</Td>
              <Td>{t.skill} {!t.skill_match && <Badge tone="red">mismatch</Badge>}</Td><Td>{t.hours}h</Td>
              <Td>{t.est_days ?? "–"} d</Td><Td>{t.deadline_days} d</Td>
              <Td><Badge>{t.delay_level}</Badge> <span className="text-xs text-slate-400">{t.delay_risk_score}</span></Td><Td><Badge>{t.status}</Badge></Td>
            </tr>
          ))}
        </Table>
        <p className="mt-3 text-xs text-slate-500">Scores are transparent rules (deadline vs. estimated finish time, utilization, skill match) – not a trained prediction model.</p>
      </Card>
    </div>
  );
}
