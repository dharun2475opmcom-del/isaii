import React, { useEffect, useState } from "react";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { api, errText } from "../api";
import { useAuth } from "../auth/AuthContext.jsx";
import { Alert, Badge, Btn, Card, Field, Loading, inputCls } from "../components.jsx";

const empty = { name: "", client: "", description: "", start_date: "", due_date: "", status: "active" };

export default function Projects({ tick, refresh }) {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const isManager = user?.role === "manager";
  const [data, setData] = useState(null);
  const [form, setForm] = useState(empty);
  const [editing, setEditing] = useState(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.get("/state").then((r) => setData(r.data)).catch((e) => setErr(errText(e)));
  }, [tick]);

  const save = async () => {
    setErr("");
    try {
      if (editing) await api.put(`/projects/${editing}`, form);
      else await api.post("/projects", form);
      setForm(empty);
      setEditing(null);
      refresh();
    } catch (e) { setErr(errText(e)); }
  };

  const edit = (project) => {
    setEditing(project.id);
    setForm({
      name: project.name,
      client: project.client || "",
      description: project.description || "",
      start_date: project.start_date || "",
      due_date: project.due_date || "",
      status: project.status,
    });
  };

  const remove = async (project) => {
    setErr("");
    try {
      await api.delete(`/projects/${project.id}`);
      refresh();
    } catch (e) { setErr(errText(e)); }
  };

  if (!data) return <Loading />;
  const employeeName = (id) => data.employees.find((employee) => employee.id === id)?.name || "Unassigned";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Company Projects</h1>
        <p className="text-sm text-slate-500">Track project delivery. The agent plans open work across all active projects.</p>
      </div>
      {err && <Alert>{err}</Alert>}

      {(isAdmin || (isManager && editing)) && (
      <Card title={editing ? "Edit project" : "Add project"}>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Project name *"><input className={inputCls} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. Customer Portal" /></Field>
          <Field label="Client / team"><input className={inputCls} value={form.client} onChange={(e) => setForm({ ...form, client: e.target.value })} placeholder="e.g. Internal" /></Field>
          <Field label="Status">
            <select className={inputCls} value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
              <option value="active">Active</option><option value="completed">Completed</option>
            </select>
          </Field>
          <Field label="Start date"><input type="date" className={inputCls} value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} /></Field>
          <Field label="Due date"><input type="date" className={inputCls} value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} /></Field>
          <Field label="Description"><input className={inputCls} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="Short project summary" /></Field>
        </div>
        <div className="mt-4 flex gap-2">
          <Btn onClick={save} disabled={!form.name.trim()}><Plus size={16} />{editing ? "Save project" : "Add project"}</Btn>
          {editing && <Btn variant="ghost" onClick={() => { setEditing(null); setForm(empty); }}>Cancel</Btn>}
        </div>
        <p className="mt-3 text-xs text-slate-500">Projects with pending tasks can’t be marked completed or deleted.</p>
      </Card>
      )}

      <div className="grid gap-4 xl:grid-cols-2">
        {data.projects.map((project) => {
          const tasks = data.tasks.filter((task) => task.project_id === project.id);
          return (
            <Card key={project.id} title={project.name} action={<Badge tone={project.status === "active" ? "green" : "gray"}>{project.status}</Badge>}>
              <div className="flex flex-wrap justify-between gap-2 text-xs text-slate-500">
                <span>{project.client || "No client/team specified"}</span>
                <span>{project.start_date || "No start date"}{project.due_date ? ` · Due ${project.due_date}` : ""}</span>
              </div>
              {project.description && <p className="mt-2 text-sm text-slate-600">{project.description}</p>}
              <div className="mt-4 grid grid-cols-3 gap-3 text-center">
                <div className="rounded-lg bg-slate-50 p-3"><p className="text-lg font-bold">{project.total_tasks}</p><p className="text-xs text-slate-500">Total work</p></div>
                <div className="rounded-lg bg-amber-50 p-3"><p className="text-lg font-bold text-amber-700">{project.pending_tasks}</p><p className="text-xs text-slate-500">Pending</p></div>
                <div className="rounded-lg bg-emerald-50 p-3"><p className="text-lg font-bold text-emerald-700">{project.completed_tasks}</p><p className="text-xs text-slate-500">Completed</p></div>
              </div>
              <div className="mt-3 h-2 rounded-full bg-slate-100">
                <div className="h-2 rounded-full bg-emerald-500" style={{ width: `${project.progress}%` }} />
              </div>
              <p className="mt-1 text-right text-xs text-slate-500">{project.progress}% complete</p>
              {tasks.length > 0 && (
                <ul className="mt-3 divide-y divide-slate-100">
                  {tasks.map((task) => (
                    <li key={task.id} className="flex items-center justify-between gap-3 py-2 text-sm">
                      <span className="min-w-0 truncate"><b>{task.name}</b><span className="ml-2 text-xs text-slate-500">{employeeName(task.assignee)}</span></span>
                      <Badge tone={task.status === "done" ? "green" : "amber"}>{task.status === "done" ? "completed" : "pending"}</Badge>
                    </li>
                  ))}
                </ul>
              )}
              <div className="mt-3 flex justify-end gap-2">
                {(isAdmin || isManager) && <button title="Edit project" onClick={() => edit(project)} className="p-1 text-slate-500 hover:text-blue-600"><Pencil size={16} /></button>}
                {isAdmin && <button title="Delete project" onClick={() => remove(project)} disabled={project.total_tasks > 0} className="p-1 text-slate-500 hover:text-red-600 disabled:opacity-30"><Trash2 size={16} /></button>}
              </div>
            </Card>
          );
        })}
        {data.projects.length === 0 && <Card><p className="text-sm text-slate-500">Add a project before creating tasks or running assignments.</p></Card>}
      </div>
    </div>
  );
}
