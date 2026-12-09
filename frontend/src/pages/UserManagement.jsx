import React, { useEffect, useState } from "react";
import { CheckCircle2, History, Pencil, Plus, Shield, UserCheck, UserMinus, UserPlus } from "lucide-react";
import { api, errText } from "../api";
import { useAuth } from "../auth/AuthContext.jsx";
import { Alert, Badge, Btn, Card, Field, Loading, Table, Td, inputCls } from "../components.jsx";

const emptyForm = {
  full_name: "",
  email: "",
  password: "",
  role: "employee",
  department: "",
  job_title: "",
  employee_code: "",
  managed_project_ids: [],
  skills: "",
  capacity: 40,
};

export default function UserManagement({ tick, refresh }) {
  const { user: me } = useAuth();
  const [users, setUsers] = useState(null);
  const [projects, setProjects] = useState([]);
  const [logs, setLogs] = useState([]);
  const [form, setForm] = useState(emptyForm);
  const [editing, setEditing] = useState(null);
  const [roleFilter, setRoleFilter] = useState("");
  const [search, setSearch] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  const load = () => {
    Promise.all([
      api.get("/users", { params: { role: roleFilter || undefined, q: search || undefined } }),
      api.get("/projects"),
      api.get("/audit-logs", { params: { limit: 30 } }),
    ])
      .then(([uRes, pRes, lRes]) => {
        setUsers(uRes.data);
        setProjects(pRes.data);
        setLogs(lRes.data);
      })
      .catch((e) => setErr(errText(e)));
  };

  useEffect(load, [tick, roleFilter]);

  const toggleProject = (pid) => {
    setForm((prev) => {
      const exists = prev.managed_project_ids.includes(pid);
      return {
        ...prev,
        managed_project_ids: exists
          ? prev.managed_project_ids.filter((x) => x !== pid)
          : [...prev.managed_project_ids, pid],
      };
    });
  };

  const saveUser = async () => {
    setErr("");
    setNotice("");
    setBusy(true);
    try {
      if (editing) {
        await api.put(`/users/${editing}`, {
          full_name: form.full_name,
          email: form.email,
          department: form.department,
          job_title: form.job_title,
          employee_code: form.employee_code || null,
          managed_project_ids: form.role === "manager" ? form.managed_project_ids : undefined,
        });
        setNotice(`Updated account for ${form.full_name}.`);
      } else {
        await api.post("/users", {
          full_name: form.full_name,
          email: form.email,
          password: form.password,
          role: form.role,
          department: form.department,
          job_title: form.job_title,
          employee_code: form.employee_code || null,
          managed_project_ids: form.role === "manager" ? form.managed_project_ids : [],
          create_employee_profile: form.role === "employee",
          skills: form.skills.split(",").map((s) => s.trim()).filter(Boolean),
          capacity: +form.capacity || 40,
        });
        setNotice(`Created ${form.role} account for ${form.full_name}.`);
      }
      setForm(emptyForm);
      setEditing(null);
      refresh();
      load();
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(false);
    }
  };

  const startEdit = (u) => {
    setEditing(u.id);
    setErr("");
    setNotice("");
    setForm({
      ...emptyForm,
      full_name: u.full_name,
      email: u.email,
      role: u.role,
      department: u.department || "",
      job_title: u.job_title || "",
      employee_code: u.employee_code || "",
      managed_project_ids: u.managed_project_ids || [],
    });
  };

  const toggleStatus = async (u) => {
    setErr("");
    setNotice("");
    try {
      await api.patch(`/users/${u.id}/status`, { is_active: !u.is_active });
      setNotice(`${u.full_name} is now ${!u.is_active ? "active" : "deactivated"}.`);
      refresh();
      load();
    } catch (e) {
      setErr(errText(e));
    }
  };

  const changeRole = async (u, nextRole) => {
    if (nextRole === u.role) return;
    setErr("");
    setNotice("");
    try {
      await api.patch(`/users/${u.id}/role`, {
        role: nextRole,
        managed_project_ids: nextRole === "manager" ? u.managed_project_ids || [] : [],
      });
      setNotice(`Changed ${u.full_name}'s role to ${nextRole}.`);
      refresh();
      load();
    } catch (e) {
      setErr(errText(e));
    }
  };

  if (!users) return <Loading />;

  const roleTone = { admin: "red", manager: "blue", employee: "green" };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">User Management &amp; RBAC</h1>
        <p className="text-sm text-slate-500">
          Create Admin, Manager, and Employee accounts, assign roles and project scopes, and activate or deactivate access.
        </p>
      </div>

      {err && <Alert>{err}</Alert>}
      {notice && (
        <Alert tone="green">
          <span className="flex items-center gap-2"><CheckCircle2 size={16} /> {notice}</span>
        </Alert>
      )}

      <Card title={editing ? "Edit user account" : "Create new user account (Admin only)"}>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Full name *">
            <input className={inputCls} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} placeholder="Jane Doe" />
          </Field>
          <Field label="Work email *">
            <input type="email" className={inputCls} value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="jane@company.com" />
          </Field>
          {!editing && (
            <Field label="Initial password *">
              <input type="password" className={inputCls} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} placeholder="Min 8 chars, Aa1!" />
            </Field>
          )}
          {!editing && (
            <Field label="Role *">
              <select className={inputCls} value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                <option value="employee">Employee</option>
                <option value="manager">Manager</option>
                <option value="admin">Admin</option>
              </select>
            </Field>
          )}
          <Field label="Department">
            <input className={inputCls} value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} placeholder="Engineering" />
          </Field>
          <Field label="Job title">
            <input className={inputCls} value={form.job_title} onChange={(e) => setForm({ ...form, job_title: e.target.value })} placeholder="Engineering Manager" />
          </Field>
          <Field label="Employee code (optional)">
            <input className={inputCls} value={form.employee_code} onChange={(e) => setForm({ ...form, employee_code: e.target.value })} placeholder="EMP-104" />
          </Field>
          {!editing && form.role === "employee" && (
            <Field label="Skills (comma separated)">
              <input className={inputCls} value={form.skills} onChange={(e) => setForm({ ...form, skills: e.target.value })} placeholder="Python, React" />
            </Field>
          )}
        </div>

        {form.role === "manager" && (
          <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-600">Authorized projects for this manager</p>
            <div className="flex flex-wrap gap-3">
              {projects.map((p) => (
                <label key={p.id} className="flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700">
                  <input
                    type="checkbox"
                    checked={form.managed_project_ids.includes(p.id)}
                    onChange={() => toggleProject(p.id)}
                  />
                  {p.name}
                </label>
              ))}
              {projects.length === 0 && <span className="text-xs text-slate-500">No projects exist yet.</span>}
            </div>
          </div>
        )}

        {!editing && form.role === "employee" && (
          <p className="mt-4 text-xs text-slate-500">
            An employee workload profile is created and linked to this login automatically.
          </p>
        )}

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <Btn onClick={saveUser} disabled={busy || !form.full_name.trim() || !form.email.trim() || (!editing && !form.password)}>
            {editing ? <Plus size={16} /> : <UserPlus size={16} />}
            {busy ? "Saving..." : editing ? "Save changes" : "Create account"}
          </Btn>
          {editing && (
            <Btn variant="ghost" onClick={() => { setEditing(null); setForm(emptyForm); }}>
              Cancel
            </Btn>
          )}
        </div>
      </Card>

      <Card
        title={`User Accounts (${users.length})`}
        action={
          <div className="flex flex-wrap items-center gap-2">
            <input
              className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs focus:border-blue-500 focus:outline-none"
              placeholder="Search name, email, dept..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && load()}
            />
            <select
              className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs"
              value={roleFilter}
              onChange={(e) => setRoleFilter(e.target.value)}
            >
              <option value="">All roles</option>
              <option value="admin">Admin</option>
              <option value="manager">Manager</option>
              <option value="employee">Employee</option>
            </select>
            <Btn variant="ghost" className="px-3 py-1.5 text-xs" onClick={load}>Filter</Btn>
          </div>
        }
      >
        <Table head={["User", "Role", "Dept & Title", "Scope / Link", "Status", "Last Login", "Actions"]}>
          {users.map((u) => (
            <tr key={u.id}>
              <Td>
                <div className="font-semibold text-slate-900">{u.full_name} {u.id === me?.id && <Badge tone="blue">you</Badge>}</div>
                <div className="text-xs text-slate-400">{u.email}</div>
              </Td>
              <Td>
                <div className="flex items-center gap-2">
                  <Badge tone={roleTone[u.role] || "gray"}>{u.role}</Badge>
                  <select
                    aria-label={`Change role for ${u.full_name}`}
                    disabled={u.id === me?.id}
                    value={u.role}
                    onChange={(e) => changeRole(u, e.target.value)}
                    className="rounded border border-slate-200 bg-white px-2 py-1 text-xs disabled:opacity-50"
                  >
                    <option value="admin">admin</option>
                    <option value="manager">manager</option>
                    <option value="employee">employee</option>
                  </select>
                </div>
              </Td>
              <Td>
                <div className="text-xs font-medium text-slate-700">{u.department || "-"}</div>
                <div className="text-xs text-slate-400">{u.job_title || "-"}</div>
              </Td>
              <Td className="text-xs text-slate-500">
                {u.role === "manager" ? `${u.managed_project_ids?.length || 0} project(s)` : u.employee_id ? `Emp #${u.employee_id}` : "-"}
              </Td>
              <Td>
                <Badge tone={u.is_active ? "green" : "red"}>{u.is_active ? "Active" : "Deactivated"}</Badge>
              </Td>
              <Td className="text-xs text-slate-500">{u.last_login_at ? u.last_login_at.replace("T", " ") : "Never"}</Td>
              <Td className="whitespace-nowrap">
                <button title="Edit user" onClick={() => startEdit(u)} className="p-1 text-slate-500 hover:text-blue-600">
                  <Pencil size={15} />
                </button>
                <button
                  title={u.is_active ? "Deactivate account" : "Activate account"}
                  disabled={u.id === me?.id}
                  onClick={() => toggleStatus(u)}
                  className="p-1 text-slate-500 hover:text-amber-600 disabled:opacity-40"
                >
                  {u.is_active ? <UserMinus size={15} /> : <UserCheck size={15} />}
                </button>
              </Td>
            </tr>
          ))}
        </Table>
      </Card>

      <Card title="Recent Security & Admin Audit Logs" action={<Shield size={16} className="text-slate-400" />}>
        {logs.length === 0 ? (
          <p className="text-sm text-slate-500">No audit events recorded yet.</p>
        ) : (
          <Table head={["Time", "Actor", "Action", "Target", "Details"]}>
            {logs.map((l) => (
              <tr key={l.id}>
                <Td className="whitespace-nowrap text-xs text-slate-500">{l.created_at.replace("T", " ")}</Td>
                <Td className="text-xs font-semibold">{l.actor_name || l.actor_user_id || "system"}</Td>
                <Td><Badge tone="blue">{l.action}</Badge></Td>
                <Td className="text-xs text-slate-500">{l.target_type} {l.target_id}</Td>
                <Td className="text-xs text-slate-600">{l.details}</Td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
    </div>
  );
}
