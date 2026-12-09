import React, { useState } from "react";
import { Briefcase, Eye, EyeOff, Lock, Mail, Scale, ShieldCheck, User } from "lucide-react";
import { errText } from "../api";
import { useAuth } from "../auth/AuthContext.jsx";
import { Alert, Btn, Field, inputCls } from "../components.jsx";

const PORTALS = [
  { id: "employee", label: "Employee Login", icon: User, desc: "View your tasks, workload & schedule" },
  { id: "manager", label: "Manager Login", icon: Briefcase, desc: "Managers and administrators" },
];

export default function Login() {
  const { login } = useAuth();
  const [portal, setPortal] = useState("manager");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPass, setShowPass] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const activePortal = PORTALS.find((p) => p.id === portal) || PORTALS[0];

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErr("");
    const trimmed = email.trim();
    if (!trimmed) {
      setErr("Please enter your work email address.");
      return;
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmed)) {
      setErr("Please enter a valid email address.");
      return;
    }
    if (!password) {
      setErr("Please enter your password.");
      return;
    }
    setBusy(true);
    try {
      await login(trimmed, password, portal);
    } catch (ex) {
      setErr(errText(ex));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-slate-950 via-slate-900 to-blue-950 px-4 py-10">
      <div className="w-full max-w-md overflow-hidden rounded-3xl border border-slate-800 bg-white shadow-2xl">
        <div className="bg-slate-900 px-8 py-7 text-white">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-blue-600 shadow-lg shadow-blue-500/30">
              <Scale size={22} />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight">WorkBalance</h1>
              <p className="text-xs text-slate-300">AI Workforce Optimization &amp; RBAC Platform</p>
            </div>
          </div>
          <p className="mt-4 flex items-center gap-2 text-xs text-blue-200">
            <ShieldCheck size={14} className="text-emerald-400" />
            Choose your sign-in portal below
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5 p-8" noValidate>
          <div className="grid grid-cols-2 gap-2 rounded-2xl bg-slate-100 p-1.5" role="tablist" aria-label="Login portal">
            {PORTALS.map((opt) => {
              const Icon = opt.icon;
              const selected = portal === opt.id;
              return (
                <button
                  key={opt.id}
                  type="button"
                  role="tab"
                  aria-selected={selected}
                  onClick={() => {
                    setPortal(opt.id);
                    setErr("");
                  }}
                  className={
                    "flex items-center justify-center gap-1.5 rounded-xl px-2 py-2.5 text-xs font-semibold transition " +
                    (selected ? "bg-white text-blue-700 shadow-sm" : "text-slate-600 hover:text-slate-900")
                  }
                >
                  <Icon size={14} />
                  <span>{opt.label}</span>
                </button>
              );
            })}
          </div>

          <div>
            <h2 className="text-lg font-bold text-slate-900">{activePortal.label}</h2>
            <p className="text-xs text-slate-500">{activePortal.desc}</p>
          </div>

          {err && <Alert>{err}</Alert>}

          <Field label="Work Email">
            <div className="relative">
              <Mail size={16} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="email"
                autoComplete="email"
                className={`${inputCls} pl-10`}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="name@company.com"
                disabled={busy}
              />
            </div>
          </Field>

          <Field label="Password">
            <div className="relative">
              <Lock size={16} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type={showPass ? "text" : "password"}
                autoComplete="current-password"
                className={`${inputCls} pl-10 pr-11`}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
                disabled={busy}
              />
              <button
                type="button"
                aria-label={showPass ? "Hide password" : "Show password"}
                onClick={() => setShowPass(!showPass)}
                className="absolute right-3 top-1/2 -translate-y-1/2 rounded-lg p-1 text-slate-400 hover:text-slate-700"
              >
                {showPass ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
          </Field>

          <Btn type="submit" disabled={busy} className="w-full py-3">
            {busy ? "Signing in..." : `Sign in as ${activePortal.id.charAt(0).toUpperCase() + activePortal.id.slice(1)}`}
          </Btn>

          <p className="text-center text-xs text-slate-400">
            Accounts are managed by your organization&apos;s administrator. Public registration is disabled.
          </p>
        </form>
      </div>
    </div>
  );
}
