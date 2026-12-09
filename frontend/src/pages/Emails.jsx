import React, { useEffect, useState } from "react";
import { CheckCircle2, Mail, RefreshCw, Send, Settings } from "lucide-react";
import { api, errText } from "../api";
import { useAuth } from "../auth/AuthContext.jsx";
import { Alert, Badge, Btn, Card, Field, Loading, Table, Td, inputCls } from "../components.jsx";

const statusTone = {
  sent: "green",
  simulated: "blue",
  skipped: "amber",
  failed: "red",
};

const PRESETS = {
  gmail: { host: "smtp.gmail.com", port: 587, use_tls: true },
  outlook: { host: "smtp.office365.com", port: 587, use_tls: true },
};

export default function Emails({ tick, refresh }) {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const [data, setData] = useState(null);
  const [selected, setSelected] = useState(null);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [showSmtp, setShowSmtp] = useState(false);
  const [smtpForm, setSmtpForm] = useState({
    host: "smtp.gmail.com",
    port: 587,
    user: "",
    password: "",
    from_email: "",
    use_tls: true,
  });

  const load = () => {
    api
      .get("/emails")
      .then((r) => {
        setData(r.data);
        if (r.data.smtp) {
          setSmtpForm((prev) => ({
            ...prev,
            host: r.data.smtp.host || prev.host,
            port: r.data.smtp.port || 587,
            user: r.data.smtp.user || "",
            from_email: r.data.smtp.from_email || "",
            use_tls: r.data.smtp.use_tls ?? true,
          }));
        }
        if (isAdmin && !r.data.smtp_configured) setShowSmtp(true);
        if (r.data.emails.length > 0) {
          setSelected((prev) => r.data.emails.find((x) => x.id === prev?.id) || r.data.emails[0]);
        }
      })
      .catch((e) => setErr(errText(e)));
  };

  useEffect(load, [tick]);

  const saveSmtp = async () => {
    setErr("");
    setNotice("");
    setBusy(true);
    try {
      await api.post("/settings/smtp", {
        ...smtpForm,
        port: +smtpForm.port,
      });
      setSmtpForm((prev) => ({ ...prev, password: "" }));
      setNotice("SMTP settings saved to backend/.env. You can now send queued emails below.");
      setShowSmtp(false);
      refresh();
      load();
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(false);
    }
  };

  const resendOne = async (mid) => {
    setErr("");
    setNotice("");
    setBusy(true);
    try {
      const r = await api.post(`/emails/${mid}/resend`);
      if (r.data.status === "sent") {
        setNotice(`Email sent to ${r.data.recipient_email}.`);
      } else if (r.data.status === "failed") {
        setErr(`Delivery failed: ${r.data.error}`);
      } else {
        setNotice(`Email status: ${r.data.status}`);
      }
      refresh();
      load();
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(false);
    }
  };

  const resendPending = async () => {
    setErr("");
    setNotice("");
    setBusy(true);
    try {
      const r = await api.post("/emails/resend-pending");
      setNotice(`Processed ${r.data.attempted} queued email(s): ${r.data.sent} sent successfully.`);
      refresh();
      load();
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(false);
    }
  };

  if (err && !data) return <Alert>{err}</Alert>;
  if (!data) return <Loading />;

  const pendingCount = data.emails.filter((e) => e.status === "simulated" || e.status === "failed").length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Agent Email Notifications</h1>
          <p className="text-sm text-slate-500">
            Every time the agent assigns a task to an employee, it sends an email notification with the task details.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={data.smtp_configured ? "green" : "amber"}>
            {data.smtp_configured ? `SMTP live${data.smtp?.host ? ` (${data.smtp.host})` : ""}` : "Outbox mode (SMTP not configured)"}
          </Badge>
          {isAdmin && pendingCount > 0 && (
            <Btn variant="green" disabled={busy || !data.smtp_configured} onClick={resendPending}>
              <Send size={15} /> Send {pendingCount} Queued
            </Btn>
          )}
          {isAdmin && (
            <Btn variant="ghost" onClick={() => setShowSmtp(!showSmtp)}>
              <Settings size={15} /> {showSmtp ? "Hide SMTP Settings" : "SMTP Settings"}
            </Btn>
          )}
        </div>
      </div>

      {isAdmin && !data.smtp_configured && (
        <Alert tone="amber">
          <b>Why emails aren&apos;t in your inbox yet:</b> No SMTP server is configured in <code>backend\.env</code>, so notifications are saved locally with status <b>simulated</b>. Enter your SMTP details below (for Gmail, use a 16-character Google App Password) and click <b>Send Queued</b>.
        </Alert>
      )}
      {err && <Alert>{err}</Alert>}
      {notice && (
        <Alert tone="green">
          <span className="flex items-center gap-2"><CheckCircle2 size={16} /> {notice}</span>
        </Alert>
      )}

      {isAdmin && showSmtp && (
        <Card
          title="SMTP Delivery Settings (saved to backend/.env)"
          action={
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setSmtpForm({ ...smtpForm, ...PRESETS.gmail })}
                className="rounded border border-slate-200 px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
              >
                Gmail preset
              </button>
              <button
                type="button"
                onClick={() => setSmtpForm({ ...smtpForm, ...PRESETS.outlook })}
                className="rounded border border-slate-200 px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
              >
                Outlook preset
              </button>
            </div>
          }
        >
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <Field label="SMTP Host *">
              <input className={inputCls} value={smtpForm.host} onChange={(e) => setSmtpForm({ ...smtpForm, host: e.target.value })} placeholder="smtp.gmail.com" />
            </Field>
            <Field label="Port">
              <input type="number" className={inputCls} value={smtpForm.port} onChange={(e) => setSmtpForm({ ...smtpForm, port: e.target.value })} />
            </Field>
            <Field label="SMTP Username / Email *">
              <input className={inputCls} value={smtpForm.user} onChange={(e) => setSmtpForm({ ...smtpForm, user: e.target.value })} placeholder="yourname@gmail.com" />
            </Field>
            <Field label="Password / App Password *">
              <input type="password" className={inputCls} value={smtpForm.password} onChange={(e) => setSmtpForm({ ...smtpForm, password: e.target.value })} placeholder={data.smtp_configured ? "(unchanged)" : "16-char App Password"} />
            </Field>
            <Field label="From Email (optional)">
              <input className={inputCls} value={smtpForm.from_email} onChange={(e) => setSmtpForm({ ...smtpForm, from_email: e.target.value })} placeholder="defaults to username" />
            </Field>
          </div>
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700">
              <input
                type="checkbox"
                checked={!!smtpForm.use_tls}
                onChange={(e) => setSmtpForm({ ...smtpForm, use_tls: e.target.checked })}
                className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
              />
              Use STARTTLS (recommended for port 587)
            </label>
            <Btn onClick={saveSmtp} disabled={busy || !smtpForm.host || !smtpForm.user}>
              {busy ? "Saving…" : "Save SMTP Settings"}
            </Btn>
          </div>
        </Card>
      )}

      {data.emails.length === 0 ? (
        <Card>
          <div className="py-8 text-center text-sm text-slate-500">
            <Mail className="mx-auto mb-2 text-blue-600" />
            No assignment emails sent yet. Register a new employee or approve an AI Agent plan to trigger email notifications.
          </div>
        </Card>
      ) : (
        <div className="grid gap-6 xl:grid-cols-3">
          <Card title={`Sent / Queued Emails (${data.emails.length})`} className="xl:col-span-2">
            <Table head={["Time", "Employee", "Recipient", "Task", "Status", ""]}>
              {data.emails.map((em) => (
                <tr
                  key={em.id}
                  onClick={() => setSelected(em)}
                  className={`cursor-pointer transition hover:bg-slate-50 ${selected?.id === em.id ? "bg-blue-50/70" : ""}`}
                >
                  <Td className="whitespace-nowrap text-xs text-slate-500">{em.sent_at.replace("T", " ")}</Td>
                  <Td className="font-semibold">{em.employee_name}</Td>
                  <Td className="text-xs">{em.recipient_email || "–"}</Td>
                  <Td>{em.task_name}</Td>
                  <Td>
                    <Badge tone={statusTone[em.status] || "gray"}>{em.status}</Badge>
                  </Td>
                  <Td className="whitespace-nowrap">
                    {isAdmin && em.status !== "sent" && (
                      <button
                        title="Resend email"
                        disabled={busy}
                        onClick={(ev) => {
                          ev.stopPropagation();
                          resendOne(em.id);
                        }}
                        className="p-1 text-slate-500 hover:text-blue-600 disabled:opacity-40"
                      >
                        <RefreshCw size={15} />
                      </button>
                    )}
                  </Td>
                </tr>
              ))}
            </Table>
          </Card>

          <Card title="Email Preview" action={selected && <Badge tone={statusTone[selected.status] || "gray"}>{selected.status}</Badge>}>
            {selected ? (
              <div className="space-y-3 text-sm">
                <div>
                  <p className="text-xs font-medium uppercase text-slate-400">To</p>
                  <p className="font-semibold text-slate-800">
                    {selected.employee_name} {selected.recipient_email ? `<${selected.recipient_email}>` : "(no email registered)"}
                  </p>
                </div>
                <div>
                  <p className="text-xs font-medium uppercase text-slate-400">Subject</p>
                  <p className="font-semibold text-slate-900">{selected.subject}</p>
                </div>
                {selected.error && <Alert tone="red">{selected.error}</Alert>}
                <div>
                  <p className="mb-1 flex items-center gap-1 text-xs font-medium uppercase text-slate-400">
                    <Send size={12} /> Message Body
                  </p>
                  <pre className="whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-3 font-sans text-xs leading-relaxed text-slate-700">
                    {selected.body}
                  </pre>
                </div>
              </div>
            ) : (
              <p className="text-sm text-slate-500">Select an email row to preview its contents.</p>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
