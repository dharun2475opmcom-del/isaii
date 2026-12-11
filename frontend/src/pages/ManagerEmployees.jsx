import React, { useEffect, useState } from "react";
import { Check, Copy, Pencil, Plus, Search, Trash2, UserPlus, Users } from "lucide-react";
import { api, errText } from "../api";
import { Alert, Badge, Btn, Card, Field, Loading, Table, Td, inputCls } from "../components.jsx";

const emptyForm = {
  name: "",
  email: "",
  role: "",
  department: "",
  experience: "Mid",
  skills: "",
  capacity: 40,
  other_hours: 0,
};

function employeeForm(employee) {
  return {
    name: employee.name,
    email: employee.email || "",
    role: employee.role || "",
    department: employee.department || "",
    experience: employee.experience || "Mid",
    skills: employee.skills.join(", "),
    capacity: employee.capacity,
    other_hours: employee.other_hours,
  };
}

export default function ManagerEmployees({ tick, refresh }) {
  const [employees, setEmployees] = useState(null);
  const [query, setQuery] = useState("");
  const [form, setForm] = useState(emptyForm);
  const [editingId, setEditingId] = useState(null);
  const [credentials, setCredentials] = useState(null);
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    api.get("/manager/employees")
      .then((response) => setEmployees(response.data))
      .catch((error) => setErr(errText(error)));
  }, [tick]);

  const resetForm = () => {
    setForm(emptyForm);
    setEditingId(null);
  };

  const save = async (event) => {
    event.preventDefault();
    setErr("");
    setNotice("");
    setCredentials(null);
    setBusy(true);
    const body = {
      ...form,
      email: form.email.trim(),
      skills: form.skills.split(",").map((skill) => skill.trim()).filter(Boolean),
      capacity: Number(form.capacity),
      other_hours: Number(form.other_hours),
      auto_assign: false,
    };

    try {
      if (editingId) {
        await api.put(`/employees/${editingId}`, body);
        setNotice("Employee profile updated.");
      } else {
        const response = await api.post("/employees", body);
        if (response.data.login_credentials) {
          setCredentials({
            ...response.data.login_credentials,
            credential_email: response.data.credential_email,
            login_account_reactivated: response.data.login_account_reactivated,
          });
          setNotice(
            response.data.login_account_reactivated
              ? "Employee profile created and existing login reactivated."
              : "Employee profile and login account created.",
          );
        } else {
          setNotice("Employee profile created and linked to the existing login. Existing credentials are unchanged.");
        }
      }
      resetForm();
      refresh();
    } catch (error) {
      setErr(errText(error));
    } finally {
      setBusy(false);
    }
  };

  const edit = (employee) => {
    setEditingId(employee.id);
    setForm(employeeForm(employee));
    setCredentials(null);
    setNotice("");
    setErr("");
  };

  const remove = async (employee) => {
    if (!window.confirm(`Delete ${employee.name}'s employee profile? Their login will be deactivated. Employees with open tasks must be reassigned first.`)) return;
    setErr("");
    setNotice("");
    setBusy(true);
    try {
      await api.delete(`/employees/${employee.id}`);
      if (editingId === employee.id) resetForm();
      setCredentials(null);
      setNotice(`Deleted ${employee.name}'s profile and deactivated their login.`);
      refresh();
    } catch (error) {
      setErr(errText(error));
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

  if (!employees) return err ? <Alert>{err}</Alert> : <Loading />;

  const normalizedQuery = query.trim().toLowerCase();
  const visibleEmployees = employees.filter((employee) => {
    const searchable = [
      employee.name,
      employee.email,
      employee.role,
      employee.department,
      employee.experience,
      ...employee.skills,
    ].join(" ").toLowerCase();
    return searchable.includes(normalizedQuery);
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Employee Management</h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage employee profiles across the organization and provision employee login accounts.
          </p>
        </div>
        <div className="flex items-center gap-2 rounded-xl border border-blue-100 bg-blue-50 px-3 py-2 text-sm font-medium text-blue-800">
          <Users size={16} />
          {employees.length} {employees.length === 1 ? "employee" : "employees"}
        </div>
      </div>

      {err && <Alert>{err}</Alert>}
      {notice && <Alert tone="green">{notice}</Alert>}
      {credentials && (
        <Alert tone="blue">
          <div className="space-y-2">
            <p className="font-semibold">
              {credentials.login_account_reactivated
                ? "The existing login was reactivated and its password reset. This temporary password is shown once."
                : "The temporary password is shown once below. The employee must change it at first sign-in."}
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
          </div>
        </Alert>
      )}

      <Card title={editingId ? "Update employee profile" : "Add employee"}>
        <form onSubmit={save} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Field label="Full name *">
              <input className={inputCls} value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} required />
            </Field>
            <Field label="Work email *">
              <input type="email" className={inputCls} value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} required />
            </Field>
            <Field label="Role / title">
              <input className={inputCls} value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value })} />
            </Field>
            <Field label="Department">
              <input className={inputCls} value={form.department} onChange={(event) => setForm({ ...form, department: event.target.value })} />
            </Field>
            <Field label="Experience">
              <select className={inputCls} value={form.experience} onChange={(event) => setForm({ ...form, experience: event.target.value })}>
                <option>Junior</option>
                <option>Mid</option>
                <option>Senior</option>
                <option>Lead</option>
              </select>
            </Field>
            <Field label="Skills * (comma separated)">
              <input className={inputCls} value={form.skills} onChange={(event) => setForm({ ...form, skills: event.target.value })} required />
            </Field>
            <Field label="Weekly capacity (hours)">
              <input type="number" min="1" className={inputCls} value={form.capacity} onChange={(event) => setForm({ ...form, capacity: event.target.value })} required />
            </Field>
            <Field label="Other commitments (hours)">
              <input type="number" min="0" className={inputCls} value={form.other_hours} onChange={(event) => setForm({ ...form, other_hours: event.target.value })} required />
            </Field>
          </div>
          {!editingId && (
            <p className="text-xs text-slate-500">
              A login account is created automatically. Its temporary credentials are emailed when SMTP is configured.
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            <Btn type="submit" disabled={busy || !form.name.trim() || !form.email.trim() || !form.skills.trim()}>
              {editingId ? <Pencil size={15} /> : <UserPlus size={15} />}
              {busy ? "Saving…" : editingId ? "Save changes" : "Add employee"}
            </Btn>
            {editingId && (
              <Btn type="button" variant="ghost" onClick={resetForm} disabled={busy}>Cancel</Btn>
            )}
          </div>
        </form>
      </Card>

      <Card title={`Organization directory (${visibleEmployees.length})`}>
        {employees.length > 0 && (
          <div className="relative mb-4 max-w-md">
            <Search size={16} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              className={`${inputCls} pl-10`}
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search employees, roles, departments, or skills"
              aria-label="Search employees"
            />
          </div>
        )}
        {visibleEmployees.length === 0 ? (
          <p className="py-5 text-sm text-slate-500">
            {employees.length === 0 ? "No employee profiles yet. Add an employee above." : "No employees match your search."}
          </p>
        ) : (
          <Table head={["Employee", "Role & Department", "Experience", "Skills", "Capacity", "Other commitments", "Actions"]}>
            {visibleEmployees.map((employee) => (
              <tr key={employee.id}>
                <Td>
                  <div className="font-semibold text-slate-900">{employee.name}</div>
                  <div className="text-xs text-slate-400">{employee.email || "No email listed"}</div>
                </Td>
                <Td>
                  <div>{employee.role || "-"}</div>
                  <div className="text-xs text-slate-400">{employee.department || "-"}</div>
                </Td>
                <Td>{employee.experience || "-"}</Td>
                <Td>
                  <div className="flex max-w-56 flex-wrap gap-1">
                    {employee.skills.map((skill) => <Badge key={skill} tone="blue">{skill}</Badge>)}
                    {employee.skills.length === 0 && <span className="text-slate-400">-</span>}
                  </div>
                </Td>
                <Td>{employee.capacity}h</Td>
                <Td>{employee.other_hours}h</Td>
                <Td className="whitespace-nowrap">
                  <button type="button" title="Edit employee" disabled={busy} onClick={() => edit(employee)} className="p-1 text-slate-500 hover:text-blue-600 disabled:opacity-40">
                    <Pencil size={16} />
                  </button>
                  <button type="button" title="Delete employee" disabled={busy} onClick={() => remove(employee)} className="p-1 text-slate-500 hover:text-red-600 disabled:opacity-40">
                    <Trash2 size={16} />
                  </button>
                </Td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
    </div>
  );
}
