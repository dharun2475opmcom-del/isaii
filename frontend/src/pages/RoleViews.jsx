import React, { useEffect, useState } from "react";
import { Bot, CheckCircle2, KeyRound, Mail, Shield } from "lucide-react";
import { api, errText } from "../api";
import { useAuth } from "../auth/AuthContext.jsx";
import { Alert, Badge, Bar, Btn, Card, Field, Loading, Table, Td, inputCls } from "../components.jsx";
import Feedback from "./Feedback.jsx";

export function ChangePasswordCard() {
  const { logout } = useAuth();
  const [form, setForm] = useState({ current_password: "", new_password: "", confirm: "" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");

  const submit = async (e) => {
    e.preventDefault();
    setErr("");
    setMsg("");
    if (form.new_password !== form.confirm) {
      setErr("New passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      await api.post("/auth/change-password", {
        current_password: form.current_password,
        new_password: form.new_password,
      });
      setMsg("Password updated. Redirecting to login...");
      setTimeout(() => logout(), 1200);
    } catch (ex) {
      setErr(errText(ex));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card title="Change Password" action={<KeyRound size={16} className="text-slate-400" />}>
      <form onSubmit={submit} className="space-y-4">
        {err && <Alert>{err}</Alert>}
        {msg && <Alert tone="green">{msg}</Alert>}
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label="Current password">
            <input type="password" className={inputCls} value={form.current_password} onChange={(e) => setForm({ ...form, current_password: e.target.value })} />
          </Field>
          <Field label="New password (min 8, Aa1!)">
            <input type="password" className={inputCls} value={form.new_password} onChange={(e) => setForm({ ...form, new_password: e.target.value })} />
          </Field>
          <Field label="Confirm new password">
            <input type="password" className={inputCls} value={form.confirm} onChange={(e) => setForm({ ...form, confirm: e.target.value })} />
          </Field>
        </div>
        <Btn type="submit" disabled={busy || !form.current_password || !form.new_password}>
          {busy ? "Updating..." : "Update Password"}
        </Btn>
      </form>
    </Card>
  );
}

export function TeamsOverview({ tick, title = "Teams & Department Workload", subtitle }) {
  const [d, setD] = useState(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    api.get("/dashboard").then((r) => setD(r.data)).catch((e) => setErr(errText(e)));
  }, [tick]);

  if (err) return <Alert>{err}</Alert>;
  if (!d) return <Loading />;

  const byDept = {};
  for (const e of d.employees) {
    const dept = e.department || "General";
    byDept[dept] = byDept[dept] || [];
    byDept[dept].push(e);
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">{title}</h1>
        <p className="text-sm text-slate-500">{subtitle || "Department and team capacity overview within your authorized scope."}</p>
      </div>

      {Object.keys(byDept).length === 0 ? (
        <Card><p className="text-sm text-slate-500">No employees found in your authorized teams/projects.</p></Card>
      ) : (
        Object.entries(byDept).map(([dept, members]) => {
          const avg = Math.round((members.reduce((acc, m) => acc + m.utilization, 0) / members.length) * 10) / 10;
          return (
            <Card
              key={dept}
              title={`${dept} (${members.length} member${members.length === 1 ? "" : "s"})`}
              action={<Badge tone={avg > 100 ? "red" : avg >= 85 ? "amber" : "green"}>Avg util {avg}%</Badge>}
            >
              <Table head={["Employee", "Role", "Skills", "Assigned / Capacity", "Utilization", "Status"]}>
                {members.map((e) => (
                  <tr key={e.id}>
                    <Td>
                      <div className="font-semibold text-slate-900">{e.name}</div>
                      <div className="text-xs text-slate-400">{e.email}</div>
                    </Td>
                    <Td className="text-xs">{e.role || "-"}</Td>
                    <Td>
                      <div className="flex flex-wrap gap-1">
                        {e.skills.map((s) => <Badge key={s} tone="blue">{s}</Badge>)}
                      </div>
                    </Td>
                    <Td>{e.assigned_hours}h / {e.capacity}h</Td>
                    <Td><Bar value={e.utilization} /></Td>
                    <Td><Badge>{e.status}</Badge></Td>
                  </tr>
                ))}
              </Table>
            </Card>
          );
        })
      )}
    </div>
  );
}

export function ManagerIntelligence({ go, tick }) {
  const [d, setD] = useState(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    api.get("/dashboard").then((r) => setD(r.data)).catch((e) => setErr(errText(e)));
  }, [tick]);

  if (err) return <Alert>{err}</Alert>;
  if (!d) return <Loading />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">WorkBalance Intelligence</h1>
          <p className="text-sm text-slate-500">Risk indicators and capacity bottlenecks across your authorized projects.</p>
        </div>
        <Btn onClick={() => go("agent")}><Bot size={16} /> Open AI Agent Decisions</Btn>
      </div>
      <div className="grid gap-6 xl:grid-cols-2">
        <Card title="At-Risk Employees (Authorized Teams)">
          <Table head={["Employee", "Assigned / Cap", "Utilization", "Risk", "Status"]}>
            {d.employees.map((e) => (
              <tr key={e.id}>
                <Td className="font-semibold">{e.name}</Td>
                <Td>{e.assigned_hours}h / {e.capacity}h</Td>
                <Td><Bar value={e.utilization} /></Td>
                <Td><Badge>{e.risk_level}</Badge></Td>
                <Td><Badge>{e.status}</Badge></Td>
              </tr>
            ))}
          </Table>
        </Card>
        <Card title="Task Delay & Skill Mismatch Signals">
          <Table head={["Task", "Assignee", "Skill", "Est. vs Deadline", "Status"]}>
            {d.tasks.map((t) => (
              <tr key={t.id}>
                <Td className="font-semibold">{t.name}</Td>
                <Td>{t.assignee_name}</Td>
                <Td>{t.skill} {!t.skill_match && <Badge tone="red">mismatch</Badge>}</Td>
                <Td>{t.est_days ?? "-"}d / {t.deadline_days}d</Td>
                <Td><Badge>{t.status}</Badge></Td>
              </tr>
            ))}
          </Table>
        </Card>
      </div>
    </div>
  );
}

export function AdminReports({ go, tick }) {
  const [empFeedback, setEmpFeedback] = useState([]);
  const [logs, setLogs] = useState([]);
  useEffect(() => {
    api.get("/employee-feedback").then((r) => setEmpFeedback(r.data)).catch(() => {});
    api.get("/audit-logs", { params: { limit: 15 } }).then((r) => setLogs(r.data)).catch(() => {});
  }, [tick]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Company-Wide Reports</h1>
          <p className="text-sm text-slate-500">Workload optimization outcomes, confidential employee feedback, and audit activity.</p>
        </div>
        <div className="flex gap-2">
          <Btn variant="ghost" onClick={() => go("agent")}><Bot size={15} /> AI Agent</Btn>
          <Btn variant="ghost" onClick={() => go("emails")}><Mail size={15} /> Email Log</Btn>
        </div>
      </div>

      <Feedback tick={tick} />

      <Card title="Confidential Employee Feedback & Support Requests (Admin Only)" action={<Shield size={16} className="text-slate-400" />}>
        {empFeedback.length === 0 ? (
          <p className="text-sm text-slate-500">No employee workload feedback submitted yet.</p>
        ) : (
          <Table head={["Time", "Employee", "Category", "Subject", "Message"]}>
            {empFeedback.map((item) => (
              <tr key={item.id}>
                <Td className="whitespace-nowrap text-xs text-slate-500">{item.created_at.replace("T", " ")}</Td>
                <Td className="font-semibold">{item.user_name || item.user_email}</Td>
                <Td><Badge tone="blue">{item.category}</Badge></Td>
                <Td className="font-medium">{item.subject}</Td>
                <Td className="text-xs text-slate-600">{item.message}</Td>
              </tr>
            ))}
          </Table>
        )}
      </Card>

      <Card title="Security Audit Trail (Latest 15 Events)">
        {logs.length === 0 ? (
          <p className="text-sm text-slate-500">No audit logs recorded.</p>
        ) : (
          <Table head={["Time", "Actor", "Action", "Details"]}>
            {logs.map((l) => (
              <tr key={l.id}>
                <Td className="whitespace-nowrap text-xs text-slate-500">{l.created_at.replace("T", " ")}</Td>
                <Td className="text-xs font-semibold">{l.actor_name || l.actor_user_id || "system"}</Td>
                <Td><Badge tone="blue">{l.action}</Badge></Td>
                <Td className="text-xs text-slate-600">{l.details}</Td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
    </div>
  );
}

export function AdminSettings({ go, refresh }) {
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const clearWorkload = async () => {
    if (!confirm("Permanently delete all employees, projects, tasks, decisions, and email history? User accounts and audit logs will be preserved.")) return;
    setErr("");
    setMsg("");
    try {
      await api.post("/reset");
      setMsg("Workload data cleared.");
      refresh();
    } catch (e) {
      setErr(errText(e));
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">System Settings</h1>
        <p className="text-sm text-slate-500">Manage SMTP email delivery and your administrator credentials.</p>
      </div>
      {err && <Alert>{err}</Alert>}
      {msg && (
        <Alert tone="green">
          <span className="flex items-center gap-2"><CheckCircle2 size={16} /> {msg}</span>
        </Alert>
      )}
      <div className="grid gap-6 md:grid-cols-2">
        <Card title="Email & SMTP Delivery">
          <p className="mb-4 text-sm text-slate-600">Configure SMTP credentials and inspect outgoing task notification emails.</p>
          <Btn onClick={() => go("emails")}><Mail size={16} /> Open SMTP &amp; Email Settings</Btn>
        </Card>
        <Card title="Workload Data">
          <p className="mb-4 text-sm text-slate-600">Permanently clear all employees, projects, tasks, decisions, and email history. User accounts and audit logs are preserved.</p>
          <Btn variant="amber" onClick={clearWorkload}>Clear Workload Data</Btn>
        </Card>
      </div>
      <ChangePasswordCard />
    </div>
  );
}
