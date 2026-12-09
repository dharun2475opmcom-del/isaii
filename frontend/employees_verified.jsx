import React, { useEffect, useState } from \"react\";
import { ArrowRight, Bot, CheckCircle2, Mail, Pencil, Plus, Sparkles, Trash2, UserPlus } from \"lucide-react\";
import { api, errText } from \"../api\";
import { Alert, Badge, Bar, Btn, Card, Field, Loading, Table, Td, inputCls } from \"../components.jsx\";

const empty = {
  name: \"\",
  email: \"\",
  role: \"\",
  department: \"\",
  experience: \"Mid\",
  skills: \"\",
  capacity: 40,
  other_hours: 0,
  age: \"\",
  auto_assign: true,
};

export default function Employees({ go, tick, refresh }) {
  const [rows, setRows] = useState(null);
  const [form, setForm] = useState(empty);
  const [editing, setEditing] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(\"\");
  const [autoResult, setAutoResult] = useState(null);

  useEffect(() => {
    api.get(\"/dashboard\").then((r) => setRows(r.data.employees)).catch((e) => setErr(errText(e)));
  }, [tick]);

  const save = async () => {
    setErr(\"\");
    setBusy(true);
    const body = {
      ...form,
      skills: form.skills.split(\",\").map((s) => s.trim()).filter(Boolean),
      capacity: +form.capacity,
      other_hours: +form.other_hours,
      age: +form.age || 0,
    };
    try {
      if (editing) {
        await api.put(/employees/, body);
        setAutoResult(null);
      } else {
        const res = await api.post(\"/employees\", body);
        setAutoResult(res.data.auto_assignment || null);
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

  const runAutoAssign = async (e) => {
    setErr(\"\");
    setBusy(true);
    try {
      const res = await api.post(/agent/auto-assign/);
      setAutoResult(res.data);
      refresh();
    } catch (ex) {
      setErr(errText(ex));
    } finally {
      setBusy(false);
    }
  };

  const edit = (e) => {
    setEditing(e.id);
    setAutoResult(null);
    setForm({
      name: e.name,
      email: e.email || \"\",
      role: e.role || \"\",
      department: e.department || \"\",
      experience: e.experience || \"Mid\",
      skills: e.skills.join(\", \"),
      capacity: e.capacity,
      other_hours: e.other_hours,
      age: e.age || \"\",
      auto_assign: true,
    });
  };

  const del = async (id) => {
    setErr(\"\");
    try {
      await api.delete(/employees/);
      refresh();
    } catch (e) {
      setErr(errText(e));
    }
  };

  if (!rows) return <Loading />;
  return (
    <div className=\"space-y-6\">
      <div>
        <h1 className=\"text-2xl font-bold text-slate-900\">Admin Employee Registration &amp; Team</h1>
        <p className=\"text-sm text-slate-500\">
          Register a new employee&apos;s details and skills in the SQLite database. The AI Agent automatically queries the database and assigns matching work.
        </p>
      </div>

      {err && <Alert>{err}</Alert>}

      {autoResult && (
        <Alert tone={autoResult.assigned_count > 0 ? \"green\" : \"blue\"}>
          <div className=\"space-y-2\">
            <div className=\"flex items-center gap-2 font-semibold\">
              {autoResult.assigned_count > 0 ? <CheckCircle2 size={18} /> : <Bot size={18} />}
              <span>{autoResult.message}</span>
            </div>
            {autoResult.moves?.length > 0 && (
              <ul className=\"space-y-1 pl-6 text-xs\">
                {autoResult.moves.map((mv) => (
                  <li key={mv.task_id} className=\"flex flex-wrap items-center gap-1.5\">
                    <b>{mv.task}</b> ({mv.hours}h): {mv.from_name} <ArrowRight size={12} /> <b>{mv.to_name}</b>
                    {mv.reason && <span className=\"text-slate-600\"> – {mv.reason}</span>}
                  </li>
                ))
              }
              </ul>
            )}
            {autoResult.emails?.length > 0 && (
              <div className=\"flex flex-wrap items-center gap-2 pl-6 pt-1 text-xs\">
                <Mail size={13} />
                <span>
                  {autoResult.emails.length} email notification(s) {autoResult.emails[0].status === \"sent\" ? \"sent\" : \"logged\"}
                  {autoResult.emails[0].recipient_email ?  to  : \"\"}
                </span>
                <button onClick={() => go(\"emails\")} className=\"font-semibold underline hover:text-emerald-900\">
                  View in Emails â†’</button>
              </div>
            )}
          </div>
        </Alert>
      )}

      <Card title={editing ? \"Edit employee details\" : \"Register new employee (Admin)\"}>
        <div className=\"grid gap-4 sm:grid-cols-2 lg:grid-cols-4\">
          <Field label=\"Full name *\">
            <input className={inputCls} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder=\"e.g. Priya Sharma\" />
          </Field>
          <Field label=\"Email\">
            <input type=\"email\" className={inputCls} value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder=\"priya@workbalance.io\" />
          </Field>
          <Field label=\"Role / Title\">
            <input className={inputCls} value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} placeholder=\"e.g. ML Engineer\" />
          </Field>
          <Field label=\"Department\">
            <input className={inputCls} value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} placeholder=\"e.g. Engineering\" />
          </Field>
          <Field label=\"Experience level\">
            <select className={inputCls} value={form.experience} onChange={(e) => setForm({ ...form, experience: e.target.value })}>
              <option>Junior</option>
              <option>Mid</option>
              <option>Senior</option>
              <option>Lead</option>
            </select>
          </Field>
          <Field label=\"Age *\">
            <input type=\"number\" className={inputCls} value={form.age} onChange={(e) => setForm({ ...form, age: e.target.value })} placeholder=\"e.g. 30\" />
          </Field>
          <Field label=\"Skills * (comma separated)\">
            <input className={inputCls} value={form.skills} onChange={(e) => setForm({ ...form, skills: e.target.value })} placeholder=\"Python, ML, React\" />
          </Field>
          <Field label=\"Weekly capacity (h)\">
            <input type=\"number\" className={inputCls} value={form.capacity} onChange={(e) => setForm({ ...form, capacity: e.target.value })} />
          </Field>
          <Field label=\"Other commitments (h)\">
            <input type=\"number\" className={inputCls} value={form.other_hours} onChange={(e) => setForm({ ...form, other_hours: e.target.value })} />
          </Field>
        </div>

        <div className=\"mt-4 flex flex-wrap items-center justify-between gap-3\">
          {!editing ? (
            <label className=\"flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700\">
              <input
                type=\"checkbox\"
                checked={form.auto_assign}
                onChange={(e) => setForm({ ...form, auto_assign: e.target.checked })}
                className=\"h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500\"
              />
              <Sparkles size={14} className=\"text-blue-600\" />
              Let AI Agent access the database and automatically assign matching work to this employee
            </label>
          ) : (
            <span className=\"text-xs text-slate-500\">Editing employee record in SQLite database.</span>
          )}
          <div className=\"flex items-center gap-2\">
            <Btn onClick={save} disabled={busy || !form.name.trim() || !form.skills.trim()}>
              {editing ? <Plus size={16} /> : <UserPlus size={16} />}
              {busy ? \"Processingâ€¦\" : editing ? \"Save changes\" : \"Register & Auto-Assign\"}
            </Btn>
            {editing && (
              <Btn variant=\"ghost\" onClick={() => { setEditing(null); setForm(empty); }}>
                Cancel
              </Btn>
            )}
          </div>
        </div>
        <p className=\"mt-3 text-xs text-slate-500\">
          Other commitments = meetings, support and other non-reassignable hours. Assigned hours = other commitments + assigned task hours.
        </p>
      </Card>

      <Card title={Team Directory ( employees in database)}>        <Table head={[\"Employee\", \"Role & Dept\", \"Skills\", \"Capacity\", \"Other\", \"Task hrs\", \"Assigned\", \"Utilization\", \"Status\", \"\"]}>          {rows.map((e) => (
            <tr key={e.id}>
              <Td>
                <div className=\"font-semibold text-slate-900\">{e.name}</div>
                {e.email && <div className=\"text-xs text-slate-400\">{e.email}</div>}
              </Td>
              <Td>
                <div className=\"text-slate-800\">{e.role || \"–\"}</div>
                <div className=\"text-xs text-slate-400\">
                  {[e.department, e.experience].filter(Boolean).join(\" · \") || \"–\"}
                </div>
              </Td>
              <Td>
                <div className=\"flex flex-wrap gap-1\">
                  {e.skills.map((s) => (
                    <Badge key={s} tone=\"blue\">{s}</Badge>
                  ))}
                </div>
              </Td>
              <Td>{e.capacity}h</Td>
              <Td>{e.other_hours}h</Td>
              <Td>{e.task_hours}h</Td>
              <Td className=\"font-semibold\">{e.assigned_hours}h</Td>
              <Td><Bar value={e.utilization} /></Td>
              <Td><Badge>{e.status}</Badge></Td>
              <Td className=\"whitespace-nowrap\">
                <button
                  title=\"Auto-assign matching tasks from database\"
                  disabled={busy}
                  onClick={() => runAutoAssign(e)}
                  className=\"p-1 text-slate-500 hover:text-emerald-600 disabled:opacity-40\"
                >
                  <Bot size={16} />
                </button>
                <button title=\"Edit employee\" onClick={() => edit(e)} className=\"p-1 text-slate-500 hover:text-blue-600\">
                  <Pencil size={16} />
                </button>
                <button title=\"Delete employee\" onClick={() => del(e.id)} className=\"p-1 text-slate-500 hover:text-red-600\">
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

