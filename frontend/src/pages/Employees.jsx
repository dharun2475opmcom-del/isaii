import React, { useEffect, useState } from "react";
import { ArrowRight, Bot, Check, CheckCircle2, Copy, Mail, Pencil, Plus, Sparkles, Trash2, UserPlus } from "lucide-react";
import { api, errText } from "../api";
import { Alert, Badge, Bar, Btn, Card, Field, Loading, Table, Td, inputCls } from "../components.jsx";

const empty = {
  name: "",
  email: "",
  role: "",
  department: "",
  experience: "Mid",
  skills: "",
  capacity: 40,
  other_hours: 0,
  auto_assign: true,
};

export default function Employees({ go, tick, refresh }) {
  const [rows, setRows] = useState(null);
  const [form, setForm] = useState(empty);
  const [editing, setEditing] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");
  const [autoResult, setAutoResult] = useState(null);
  const [credentials, setCredentials] = useState(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    api.get("/dashboard").then((r) => setRows(r.data.employees)).catch((e) => setErr(errText(e)));
  }, [tick]);

  const save = async () => {
    setErr("");
    setNotice("");
    setCredentials(null);
    setBusy(true);
    const body = {
      ...form,
      skills: form.skills.split(",").map((s) => s.trim()).filter(Boolean),
      capacity: +form.capacity,
      other_hours: +form.other_hours,
    };
    try {
      if (editing) {
        await api.put(`/employees/${editing}`, body);
        setAutoResult(null);
      } else {
        const res = await api.post("/employees", body);
        setAutoResult(res.data.auto_assignment || null);
        if (res.data.login_credentials) {
          setCredentials({
            ...res.data.login_credentials,
            credential_email: res.data.credential_email,
            login_account_reactivated: res.data.login_account_reactivated,
          });
        } else {
          setNotice("Employee profile created and linked to the existing login. Existing credentials are unchanged.");
        }
      }
      setForm(empty);
      setEditing(null);
      refresh();
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(false);
    }
  };

  const copyTemporaryPassword = async () => {
    try {
      await navigator.clipboard.writeText(credentials.temporary_password);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      setErr("Could not copy the temporary password. Select it and copy it manually.");
    }
  };

  const runAutoAssign = async (employee) => {
    setErr("");
    setBusy(true);
    try {
      const res = await api.post(`/agent/auto-assign/${employee.id}`);
      setAutoResult(res.data);
      refresh();
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(false);
    }
  };

  const edit = (employee) => {
    setEditing(employee.id);
    setAutoResult(null);
    setCredentials(null);
    setNotice("");
    setForm({
      name: employee.name,
      email: employee.email || "",
      role: employee.role || "",
      department: employee.department || "",
      experience: employee.experience || "Mid",
      skills: employee.skills.join(", "),
      capacity: employee.capacity,
      other_hours: employee.other_hours,
      auto_assign: true,
    });
  };

  const del = async (id) => {
    setErr("");
    setCredentials(null);
    try {
      await api.delete(`/employees/${id}`);
      refresh();
    } catch (e) {
      setErr(errText(e));
    }
  };

  if (!rows) return <Loading />;
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Admin Employee Registration &amp; Team</h1>
        <p className="text-sm text-slate-500">
          Register an employee profile and login. The AI Agent can automatically assign matching work.
        </p>
      </div>

      {err && <Alert>{err}</Alert>}
      {notice && <Alert tone="green">{notice}</Alert>}

      {credentials && (
        <Alert tone="blue">
          <div className="space-y-2">
            <p className="font-semibold">
              {credentials.login_account_reactivated
                ? "Employee profile created and existing login reactivated. The temporary password is shown once."
                : "Employee profile and login created. The temporary password is shown once below."}
            </p>
            <p>Email: <b>{credentials.email}</b></p>
            <p>
              {credentials.credential_email?.status === "sent"
                ? "Login credentials were emailed to the employee."
                : credentials.credential_email?.status === "failed"
                  ? `Credential email could not be sent: ${credentials.credential_email.error}`
                  : credentials.credential_email?.status === "simulated"
                    ? "Credential email was not sent because SMTP is not configured on this backend. On Render, an admin must add SMTP_HOST, SMTP_PORT, SMTP_USER, and SMTP_PASS to the backend service's Environment settings. A local backend/.env file is not deployed."
                    : credentials.credential_email?.status === "skipped"
                      ? `Credential email skipped: ${credentials.credential_email.error || "No email address is registered."}`
                      : "Credential email status is unavailable."}
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <code className="select-all rounded-lg bg-white px-3 py-2 font-mono text-sm">{credentials.temporary_password}</code>
              <Btn type="button" variant="ghost" onClick={copyTemporaryPassword}>
                {copied ? <Check size={15} /> : <Copy size={15} />}
                {copied ? "Copied" : "Copy temporary password"}
              </Btn>
            </div>
            <p className="text-xs">The employee must set a new password at first sign-in.</p>
          </div>
        </Alert>
      )}

      {autoResult && (
        <Alert tone={autoResult.assigned_count > 0 ? "green" : "blue"}>
          <div className="space-y-2">
            <div className="flex items-center gap-2 font-semibold">
              {autoResult.assigned_count > 0 ? <CheckCircle2 size={18} /> : <Bot size={18} />}
              <span>{autoResult.message}</span>
            </div>
            {autoResult.moves?.length > 0 && (
              <ul className="space-y-1 pl-6 text-xs">
                {autoResult.moves.map((move) => (
                  <li key={move.task_id} className="flex flex-wrap items-center gap-1.5">
                    <b>{move.task}</b> ({move.hours}h): {move.from_name} <ArrowRight size={12} /> <b>{move.to_name}</b>
                    {move.reason && <span className="text-slate-600"> - {move.reason}</span>}
                  </li>
                ))}
              </ul>
            )}
            {autoResult.emails?.length > 0 && (
              <div className="flex flex-wrap items-center gap-2 pl-6 pt-1 text-xs">
                <Mail size={13} />
                <span>
                  {autoResult.emails.length} email notification(s) {autoResult.emails[0].status === "sent" ? "sent" : "logged"}
                  {autoResult.emails[0].recipient_email ? ` to ${autoResult.emails[0].recipient_email}` : ""}.
                </span>
                <button onClick={() => go("emails")} className="font-semibold underline hover:text-emerald-900">
                  View in Emails &rarr;
                </button>
              </div>
            )}
          </div>
        </Alert>
      )}

      <Card title={editing ? "Edit employee details" : "Register new employee (Admin)"}>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Full name *">
            <input className={inputCls} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. Priya Sharma" />
          </Field>
          <Field label="Work email *">
            <input type="email" required className={inputCls} value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="priya@workbalance.io" />
          </Field>
          <Field label="Role / Title">
            <input className={inputCls} value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} placeholder="e.g. ML Engineer" />
          </Field>
          <Field label="Department">
            <input className={inputCls} value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} placeholder="e.g. Engineering" />
          </Field>
          <Field label="Experience level">
            <select className={inputCls} value={form.experience} onChange={(e) => setForm({ ...form, experience: e.target.value })}>
              <option>Junior</option>
              <option>Mid</option>
              <option>Senior</option>
              <option>Lead</option>
            </select>
          </Field>
          <Field label="Skills * (comma separated)">
            <input className={inputCls} value={form.skills} onChange={(e) => setForm({ ...form, skills: e.target.value })} placeholder="Python, ML, React" />
          </Field>
          <Field label="Weekly capacity (h)">
            <input type="number" className={inputCls} value={form.capacity} onChange={(e) => setForm({ ...form, capacity: e.target.value })} />
          </Field>
          <Field label="Other commitments (h)">
            <input type="number" className={inputCls} value={form.other_hours} onChange={(e) => setForm({ ...form, other_hours: e.target.value })} />
          </Field>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          {!editing ? (
            <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700">
              <input
                type="checkbox"
                checked={form.auto_assign}
                onChange={(e) => setForm({ ...form, auto_assign: e.target.checked })}
                className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
              />
              <Sparkles size={14} className="text-blue-600" />
              Let AI Agent access the database and automatically assign matching work to this employee
            </label>
          ) : (
            <span className="text-xs text-slate-500">Editing employee profile.</span>
          )}
          <div className="flex items-center gap-2">
            <Btn onClick={save} disabled={busy || !form.name.trim() || !form.email.trim() || !form.skills.trim()}>
              {editing ? <Plus size={16} /> : <UserPlus size={16} />}
              {busy ? "Processing..." : editing ? "Save changes" : form.auto_assign ? "Register & Auto-Assign" : "Register employee"}
            </Btn>
            {editing && (
              <Btn variant="ghost" onClick={() => { setEditing(null); setForm(empty); }}>
                Cancel
              </Btn>
            )}
          </div>
        </div>
        <p className="mt-3 text-xs text-slate-500">
          Other commitments = meetings, support and other non-reassignable hours. Assigned hours = other commitments + assigned task hours.
        </p>
      </Card>

      <Card title={`Team Directory (${rows.length} employees in database)`}>
        <Table head={["Employee", "Role & Dept", "Skills", "Capacity", "Other", "Task hrs", "Assigned", "Utilization", "Status", ""]}>
          {rows.map((employee) => (
            <tr key={employee.id}>
              <Td>
                <div className="font-semibold text-slate-900">{employee.name}</div>
                {employee.email && <div className="text-xs text-slate-400">{employee.email}</div>}
              </Td>
              <Td>
                <div className="text-slate-800">{employee.role || "-"}</div>
                <div className="text-xs text-slate-400">
                  {[employee.department, employee.experience].filter(Boolean).join(" / ") || "-"}
                </div>
              </Td>
              <Td>
                <div className="flex flex-wrap gap-1">
                  {employee.skills.map((skill) => (
                    <Badge key={skill} tone="blue">{skill}</Badge>
                  ))}
                </div>
              </Td>
              <Td>{employee.capacity}h</Td>
              <Td>{employee.other_hours}h</Td>
              <Td>{employee.task_hours}h</Td>
              <Td className="font-semibold">{employee.assigned_hours}h</Td>
              <Td><Bar value={employee.utilization} /></Td>
              <Td><Badge>{employee.status}</Badge></Td>
              <Td className="whitespace-nowrap">
                <button
                  title="Auto-assign matching tasks from database"
                  disabled={busy}
                  onClick={() => runAutoAssign(employee)}
                  className="p-1 text-slate-500 hover:text-emerald-600 disabled:opacity-40"
                >
                  <Bot size={16} />
                </button>
                <button title="Edit employee" onClick={() => edit(employee)} className="p-1 text-slate-500 hover:text-blue-600">
                  <Pencil size={16} />
                </button>
                <button title="Delete employee" onClick={() => del(employee.id)} className="p-1 text-slate-500 hover:text-red-600">
                  <Trash2 size={16} />
                </button>
              </Td>
            </tr>
          ))}
        </Table>
      </Card>
    </div>
  );
}
