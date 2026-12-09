import React, { useEffect, useState } from "react";
import { Award, Calendar, CheckCircle2, Clock, Gauge, ListChecks, MessageSquare, User } from "lucide-react";
import { api, errText } from "../api";
import { useAuth } from "../auth/AuthContext.jsx";
import { Alert, Badge, Bar, Btn, Card, Field, Loading, Stat, Table, Td, inputCls } from "../components.jsx";
import { ChangePasswordCard } from "./RoleViews.jsx";

export default function EmployeePortal({ section, go, tick, refresh }) {
  const { user } = useAuth();
  const [dash, setDash] = useState(null);
  const [profile, setProfile] = useState(null);
  const [tasks, setTasks] = useState([]);
  const [projects, setProjects] = useState([]);
  const [feedbackList, setFeedbackList] = useState([]);
  const [skillsText, setSkillsText] = useState("");
  const [otherHours, setOtherHours] = useState(0);
  const [fbForm, setFbForm] = useState({ category: "workload", subject: "", message: "" });
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  const load = () => {
    Promise.all([
      api.get("/dashboard"),
      api.get("/state"),
      api.get("/employee/me"),
      api.get("/employee-feedback"),
    ])
      .then(([dRes, sRes, pRes, fRes]) => {
        setDash(dRes.data);
        setTasks(sRes.data.tasks || []);
        setProjects(sRes.data.projects || []);
        setProfile(pRes.data);
        if (pRes.data) {
          setSkillsText((pRes.data.skills || []).join(", "));
          setOtherHours(pRes.data.other_hours || 0);
        }
        setFeedbackList(fRes.data || []);
      })
      .catch((e) => setErr(errText(e)));
  };

  useEffect(load, [tick]);

  const updateProgress = async (t, progress, status) => {
    setErr("");
    setNotice("");
    try {
      await api.patch(`/tasks/${t.id}/progress`, { progress: +progress, status });
      setNotice(`Updated progress on "${t.name}" to ${progress}%.`);
      refresh();
      load();
    } catch (e) {
      setErr(errText(e));
    }
  };

  const completeTask = async (t) => {
    const days = prompt(`Days it took to finish "${t.name}"?`, t.deadline_days);
    if (days === null) return;
    const hours = prompt("Actual hours spent?", t.hours);
    if (hours === null) return;
    setErr("");
    try {
      await api.post(`/tasks/${t.id}/complete`, { actual_days: +days, actual_hours: +hours });
      setNotice(`Marked "${t.name}" as completed.`);
      refresh();
      load();
    } catch (e) {
      setErr(errText(e));
    }
  };

  const saveProfile = async (e) => {
    e.preventDefault();
    setErr("");
    setNotice("");
    try {
      await api.put("/employee/profile", {
        skills: skillsText.split(",").map((s) => s.trim()).filter(Boolean),
        other_hours: +otherHours,
      });
      setNotice("Your work profile has been updated.");
      refresh();
      load();
    } catch (ex) {
      setErr(errText(ex));
    }
  };

  const submitFeedback = async (e) => {
    e.preventDefault();
    setErr("");
    setNotice("");
    try {
      await api.post("/employee-feedback", fbForm);
      setFbForm({ category: "workload", subject: "", message: "" });
      setNotice("Your confidential workload feedback has been submitted to Administration.");
      load();
    } catch (ex) {
      setErr(errText(ex));
    }
  };

  if (!dash) return <Loading />;

  const myEmp = dash.employees?.[0];
  const openTasks = tasks.filter((t) => t.status !== "done").sort((a, b) => a.deadline_days - b.deadline_days);
  const projectName = (pid) => projects.find((p) => p.id === pid)?.name || "Assigned Project";

  return (
    <div className="space-y-6">
      {err && <Alert>{err}</Alert>}
      {notice && (
        <Alert tone="green">
          <span className="flex items-center gap-2"><CheckCircle2 size={16} /> {notice}</span>
        </Alert>
      )}

      {section === "my-dashboard" && (
        <>
          <div className="rounded-3xl bg-gradient-to-br from-slate-950 via-slate-900 to-blue-950 px-6 py-7 text-white shadow-xl">
            <p className="text-[11px] font-bold uppercase tracking-[0.2em] text-blue-300">Employee Workspace</p>
            <h1 className="mt-1 text-2xl font-bold">Welcome back, {user.full_name}</h1>
            <p className="mt-1 text-sm text-slate-300">Track your assigned tasks, deadlines, workload capacity, and notifications.</p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Stat label="Open Tasks" value={openTasks.length} sub={`${tasks.length} total assigned`} icon={ListChecks} />
            <Stat label="Utilization" value={`${myEmp?.utilization ?? 0}%`} sub={`${myEmp?.assigned_hours ?? 0}h / ${myEmp?.capacity ?? 40}h`} tone={(myEmp?.utilization ?? 0) > 100 ? "red" : "green"} icon={Gauge} />
            <Stat label="Next Deadline" value={openTasks[0] ? `${openTasks[0].deadline_days}d` : "None"} sub={openTasks[0]?.name || "All caught up"} icon={Clock} />
            <Stat label="Active Projects" value={projects.length} sub="Authorized projects" icon={User} />
          </div>
          <Card title="My Priority Tasks" action={<Btn variant="ghost" onClick={() => go("my-tasks")}>Manage all tasks →</Btn>}>
            {openTasks.length === 0 ? (
              <p className="text-sm text-slate-500">No open tasks currently assigned to you.</p>
            ) : (
              <Table head={["Task", "Project", "Hours", "Deadline", "Priority", "Progress", "Status"]}>
                {openTasks.map((t) => (
                  <tr key={t.id}>
                    <Td className="font-semibold">{t.name}</Td>
                    <Td className="text-xs">{projectName(t.project_id)}</Td>
                    <Td>{t.hours}h</Td>
                    <Td>{t.deadline_days}d</Td>
                    <Td><Badge>{t.priority}</Badge></Td>
                    <Td>{t.progress ?? 0}%</Td>
                    <Td><Badge tone={t.status === "in_progress" ? "blue" : "gray"}>{t.status}</Badge></Td>
                  </tr>
                ))}
              </Table>
            )}
          </Card>
        </>
      )}

      {section === "my-profile" && (
        <>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">My Work Profile</h1>
            <p className="text-sm text-slate-500">View your account details and update permitted workload availability.</p>
          </div>
          <Card title="Account & Employment Details">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 text-sm">
              <div><p className="text-xs text-slate-400">Full Name</p><p className="font-semibold">{user.full_name}</p></div>
              <div><p className="text-xs text-slate-400">Email</p><p className="font-semibold">{user.email}</p></div>
              <div><p className="text-xs text-slate-400">Role</p><Badge tone="green">{user.role}</Badge></div>
              <div><p className="text-xs text-slate-400">Department</p><p className="font-semibold">{user.department || profile?.department || "-"}</p></div>
              <div><p className="text-xs text-slate-400">Job Title</p><p className="font-semibold">{user.job_title || profile?.role || "-"}</p></div>
              <div><p className="text-xs text-slate-400">Weekly Capacity</p><p className="font-semibold">{profile?.capacity ?? 40}h</p></div>
            </div>
          </Card>
          {profile && (
            <Card title="Update Permitted Availability & Skills">
              <form onSubmit={saveProfile} className="grid gap-4 sm:grid-cols-2">
                <Field label="Skills (comma separated)">
                  <input className={inputCls} value={skillsText} onChange={(e) => setSkillsText(e.target.value)} />
                </Field>
                <Field label="Other commitments (meetings/support hours)">
                  <input type="number" className={inputCls} value={otherHours} onChange={(e) => setOtherHours(e.target.value)} />
                </Field>
                <div><Btn type="submit">Save Profile Updates</Btn></div>
              </form>
            </Card>
          )}
          <ChangePasswordCard />
        </>
      )}

      {section === "my-tasks" && (
        <>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">My Tasks</h1>
            <p className="text-sm text-slate-500">Update task progress, change status, and submit task completion updates.</p>
          </div>
          <Card title={`Assigned Tasks (${tasks.length})`}>
            {tasks.length === 0 ? (
              <p className="text-sm text-slate-500">No tasks are currently assigned to you.</p>
            ) : (
              <Table head={["Task", "Project", "Skill", "Est. Hours", "Deadline", "Priority", "Progress", "Actions"]}>
                {tasks.map((t) => (
                  <tr key={t.id} className={t.status === "done" ? "opacity-60" : ""}>
                    <Td className="font-semibold">{t.name}</Td>
                    <Td className="text-xs">{projectName(t.project_id)}</Td>
                    <Td><Badge tone="blue">{t.skill}</Badge></Td>
                    <Td>{t.hours}h</Td>
                    <Td>{t.deadline_days}d</Td>
                    <Td><Badge>{t.priority}</Badge></Td>
                    <Td>
                      {t.status === "done" ? (
                        <Badge tone="green">100% done ({t.actual_days}d)</Badge>
                      ) : (
                        <div className="flex items-center gap-2">
                          <input
                            type="range"
                            min="0"
                            max="100"
                            step="10"
                            value={t.progress ?? 0}
                            onChange={(e) => updateProgress(t, e.target.value, +e.target.value > 0 ? "in_progress" : "open")}
                            className="w-24"
                          />
                          <span className="text-xs font-semibold">{t.progress ?? 0}%</span>
                        </div>
                      )}
                    </Td>
                    <Td className="whitespace-nowrap">
                      {t.status !== "done" && (
                        <div className="flex items-center gap-2">
                          <select
                            className="rounded border border-slate-200 px-2 py-1 text-xs"
                            value={t.status}
                            onChange={(e) => updateProgress(t, t.progress ?? 0, e.target.value)}
                          >
                            <option value="open">open</option>
                            <option value="in_progress">in_progress</option>
                          </select>
                          <Btn variant="green" className="px-2.5 py-1 text-xs" onClick={() => completeTask(t)}>
                            Complete
                          </Btn>
                        </div>
                      )}
                    </Td>
                  </tr>
                ))}
              </Table>
            )}
          </Card>
        </>
      )}

      {section === "my-schedule" && (
        <>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">My Schedule</h1>
            <p className="text-sm text-slate-500">Deadline-ordered queue of your assigned tasks.</p>
          </div>
          <Card title="Upcoming Task Deadlines">
            {openTasks.length === 0 ? (
              <p className="text-sm text-slate-500">No upcoming task deadlines.</p>
            ) : (
              <Table head={["Deadline", "Task", "Project", "Estimated Effort", "Priority", "Status"]}>
                {openTasks.map((t) => (
                  <tr key={t.id}>
                    <Td className="font-semibold">In {t.deadline_days} day(s)</Td>
                    <Td>{t.name}</Td>
                    <Td className="text-xs">{projectName(t.project_id)}</Td>
                    <Td>{t.hours}h</Td>
                    <Td><Badge>{t.priority}</Badge></Td>
                    <Td><Badge tone={t.status === "in_progress" ? "blue" : "gray"}>{t.status}</Badge></Td>
                  </tr>
                ))}
              </Table>
            )}
          </Card>
          <Card title="Calendar Integration (Phase 2 Placeholder)" action={<Calendar size={16} className="text-slate-400" />}>
            <p className="text-sm text-slate-500">Weekly shift calendar and meeting sync will be expanded in a future release phase.</p>
          </Card>
        </>
      )}

      {section === "my-workload" && (
        <>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">My Workload</h1>
            <p className="text-sm text-slate-500">Your personal weekly capacity, task hours, and utilization indicator.</p>
          </div>
          {myEmp ? (
            <Card title="Personal Capacity Breakdown">
              <div className="grid gap-4 sm:grid-cols-4">
                <div className="rounded-xl bg-slate-50 p-4"><p className="text-xs text-slate-500">Weekly Capacity</p><p className="text-2xl font-bold">{myEmp.capacity}h</p></div>
                <div className="rounded-xl bg-slate-50 p-4"><p className="text-xs text-slate-500">Other Commitments</p><p className="text-2xl font-bold">{myEmp.other_hours}h</p></div>
                <div className="rounded-xl bg-slate-50 p-4"><p className="text-xs text-slate-500">Assigned Task Hours</p><p className="text-2xl font-bold">{myEmp.task_hours}h</p></div>
                <div className="rounded-xl bg-slate-50 p-4"><p className="text-xs text-slate-500">Utilization</p><div className="mt-2"><Bar value={myEmp.utilization} /></div></div>
              </div>
              <p className="mt-4 text-sm text-slate-600">Current workload status: <Badge>{myEmp.status}</Badge></p>
            </Card>
          ) : (
            <Card><p className="text-sm text-slate-500">No employee workload record linked to this account yet.</p></Card>
          )}
        </>
      )}

      {section === "my-skills" && (
        <>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">My Skills &amp; Growth</h1>
            <p className="text-sm text-slate-500">Manage your verified skills used by WorkBalance for fair task matching.</p>
          </div>
          <Card title="Current Skill Profile" action={<Award size={16} className="text-blue-600" />}>
            <div className="mb-4 flex flex-wrap gap-2">
              {(profile?.skills || []).map((s) => <Badge key={s} tone="blue">{s}</Badge>)}
              {(!profile || profile.skills.length === 0) && <span className="text-sm text-slate-500">No skills registered yet.</span>}
            </div>
            {profile && (
              <form onSubmit={saveProfile} className="flex flex-wrap items-end gap-3">
                <div className="flex-1 min-w-60">
                  <Field label="Update skills (comma separated)">
                    <input className={inputCls} value={skillsText} onChange={(e) => setSkillsText(e.target.value)} />
                  </Field>
                </div>
                <Btn type="submit">Update Skills</Btn>
              </form>
            )}
          </Card>
          <Card title="Skill Growth & Training Recommendations (Phase 2 Placeholder)">
            <p className="text-sm text-slate-500">Personalized skill development goals and training tracks will be introduced in Phase 2.</p>
          </Card>
        </>
      )}

      {section === "feedback-support" && (
        <>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Feedback &amp; Support</h1>
            <p className="text-sm text-slate-500">Submit confidential workload feedback or support requests. Managers cannot view confidential submissions.</p>
          </div>
          <Card title="Submit Workload Feedback or Support Request" action={<MessageSquare size={16} className="text-blue-600" />}>
            <form onSubmit={submitFeedback} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Category">
                  <select className={inputCls} value={fbForm.category} onChange={(e) => setFbForm({ ...fbForm, category: e.target.value })}>
                    <option value="workload">Workload Balance</option>
                    <option value="support">Support Request</option>
                    <option value="schedule">Schedule / Deadline</option>
                    <option value="other">Other</option>
                  </select>
                </Field>
                <Field label="Subject *">
                  <input className={inputCls} value={fbForm.subject} onChange={(e) => setFbForm({ ...fbForm, subject: e.target.value })} placeholder="Brief summary" />
                </Field>
              </div>
              <Field label="Message *">
                <textarea rows={3} className={inputCls} value={fbForm.message} onChange={(e) => setFbForm({ ...fbForm, message: e.target.value })} placeholder="Describe your workload concern or support request..." />
              </Field>
              <Btn type="submit" disabled={!fbForm.subject.trim() || !fbForm.message.trim()}>Submit Confidentially</Btn>
            </form>
          </Card>
          <Card title={`My Previous Submissions (${feedbackList.length})`}>
            {feedbackList.length === 0 ? (
              <p className="text-sm text-slate-500">You have not submitted any feedback yet.</p>
            ) : (
              <Table head={["Submitted", "Category", "Subject", "Message", "Status"]}>
                {feedbackList.map((f) => (
                  <tr key={f.id}>
                    <Td className="whitespace-nowrap text-xs text-slate-500">{f.created_at.replace("T", " ")}</Td>
                    <Td><Badge tone="blue">{f.category}</Badge></Td>
                    <Td className="font-semibold">{f.subject}</Td>
                    <Td className="text-xs text-slate-600">{f.message}</Td>
                    <Td><Badge tone="green">{f.status}</Badge></Td>
                  </tr>
                ))}
              </Table>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
