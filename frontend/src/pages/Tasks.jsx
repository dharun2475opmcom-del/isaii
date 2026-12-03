import React, { useEffect, useState } from "react";
import { CheckCircle2, Pencil, Plus, Trash2 } from "lucide-react";
import { api, errText } from "../api";
import { Alert, Badge, Btn, Card, Field, Loading, Table, Td, inputCls } from "../components.jsx";

const empty = { name: "", skill: "", project_id: "", hours: 8, assignee: "", deadline_days: 5, priority: "Medium", auto_assign: false };

export default function Tasks({ go, tick, refresh }) {
  const [data, setData] = useState(null);
  const [form, setForm] = useState(empty);
  const [editing, setEditing] = useState(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    api.get("/state").then((r) => {
      setData(r.data);
      setForm((current) => current.project_id ? current : {
        ...current,
        project_id: r.data.projects.find((project) => project.status === "active")?.id || "",
      });
    }).catch((e) => setErr(errText(e)));
  }, [tick]);

  const save = async () => {
    setErr("");
    const body = { ...form, hours: +form.hours, deadline_days: +form.deadline_days };
    try {
      editing ? await api.put(`/tasks/${editing}`, body) : await api.post("/tasks", body);
      setForm({ ...empty, project_id: data.projects.find((project) => project.status === "active")?.id || "" }); setEditing(null); refresh();
    } catch (e) { setErr(errText(e)); }
  };
  const del = async (id) => { await api.delete(`/tasks/${id}`); refresh(); };
  const complete = async (t) => {
    const days = prompt(`Days it actually took to finish "${t.name}"?`, t.deadline_days);
    if (days === null) return;
    const hours = prompt("Actual hours spent?", t.hours);
    if (hours === null) return;
    try { await api.post(`/tasks/${t.id}/complete`, { actual_days: +days, actual_hours: +hours }); refresh(); } catch (e) { setErr(errText(e)); }
  };

  if (!data) return <Loading />;
  const name = (id) => data.employees.find((e) => e.id === id)?.name || "Unassigned";
  const projectName = (id) => data.projects.find((project) => project.id === id)?.name || "Unknown project";
  const mismatch = (t) => { const e = data.employees.find((x) => x.id === t.assignee); return e && !e.skills.map((s) => s.toLowerCase()).includes(t.skill.toLowerCase()); };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Tasks</h1>
      {err && <Alert>{err}</Alert>}
      {!data.projects.some((project) => project.status === "active") && (
        <Alert tone="amber">Create an active project before adding work or assigning tasks. <button className="ml-1 font-semibold underline" onClick={() => go("projects")}>Go to Projects</button></Alert>
      )}
      <Card title={editing ? "Edit task" : "Add task"}>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-7">
          <Field label="Task name"><input className={inputCls} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
          <Field label="Required skill"><input className={inputCls} value={form.skill} onChange={(e) => setForm({ ...form, skill: e.target.value })} /></Field>
          <Field label="Project *">
            <select className={inputCls} value={form.project_id} onChange={(e) => setForm({ ...form, project_id: e.target.value })}>
              <option value="">Select active project</option>{data.projects.filter((project) => project.status === "active").map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
            </select>
          </Field>
          <Field label="Hours"><input type="number" className={inputCls} value={form.hours} onChange={(e) => setForm({ ...form, hours: e.target.value })} /></Field>
          <Field label="Deadline (days)"><input type="number" className={inputCls} value={form.deadline_days} onChange={(e) => setForm({ ...form, deadline_days: e.target.value })} /></Field>
          <Field label="Priority">
            <select className={inputCls} value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}><option>High</option><option>Medium</option><option>Low</option></select>
          </Field>
          <Field label="Initial assignee">
            <select className={inputCls} disabled={!!editing} value={form.assignee} onChange={(e) => setForm({ ...form, assignee: e.target.value })}>
              <option value="">Unassigned (let agent propose)</option>{data.employees.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
            </select>
          </Field>
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-4">
          <Btn onClick={save} disabled={!form.name || !form.skill || !form.project_id}><Plus size={16} />{editing ? "Save" : "Add task"}</Btn>
          {editing && <Btn variant="ghost" onClick={() => { setEditing(null); setForm(empty); }}>Cancel</Btn>}
          {!editing && !form.assignee && (
            <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700">
              <input type="checkbox" checked={!!form.auto_assign} onChange={(e) => setForm({ ...form, auto_assign: e.target.checked })} className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500" />
              Auto-assign immediately to best qualified employee
            </label>
          )}
          <span className="text-xs text-slate-500">Existing assignments change via manager approval or new-hire auto-assignment.</span>
        </div>
      </Card>
      <Card title="All tasks">
        <Table head={["Task", "Project", "Skill", "Hours", "Assignee", "Deadline", "Priority", "Status", ""]}>
          {data.tasks.map((t) => (
            <tr key={t.id} className={t.status === "done" ? "opacity-60" : ""}>
              <Td className="font-semibold">{t.name}</Td><Td>{projectName(t.project_id)}</Td><Td><Badge tone="blue">{t.skill}</Badge></Td><Td>{t.hours}h</Td>
              <Td>{name(t.assignee)} {mismatch(t) && <Badge tone="red">skill mismatch</Badge>}</Td><Td>{t.deadline_days} d</Td>
              <Td><Badge>{t.priority}</Badge></Td><Td>{t.status === "done" ? <Badge tone="green">done in {t.actual_days}d</Badge> : <Badge tone="gray">open</Badge>}</Td>
              <Td className="whitespace-nowrap">
                {t.status === "open" && <>
                  <button title="Mark complete" onClick={() => complete(t)} className="p-1 text-slate-500 hover:text-emerald-600"><CheckCircle2 size={16} /></button>
                  <button title="Edit" onClick={() => { setEditing(t.id); setForm({ ...t }); }} className="p-1 text-slate-500 hover:text-blue-600"><Pencil size={16} /></button>
                </>}
                <button title="Delete" onClick={() => del(t.id)} className="p-1 text-slate-500 hover:text-red-600"><Trash2 size={16} /></button>
              </Td>
            </tr>
          ))}
        </Table>
      </Card>
    </div>
  );
}
