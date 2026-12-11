import React, { useState } from "react";
import { Activity, ArrowUpRight, Briefcase, Eye, EyeOff, Lock, Mail, Scale, ShieldCheck, Sparkles, User } from "lucide-react";
import { errText } from "../api";
import { useAuth } from "../auth/AuthContext.jsx";
import { Alert, Btn, Field, inputCls } from "../components.jsx";
import "../login.css";

const PORTALS = [
  { id: "employee", label: "Employee", icon: User, desc: "Your tasks, workload & schedule" },
  { id: "manager", label: "Manager", icon: Briefcase, desc: "Team workload and delivery insights" },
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
    if (!trimmed) return setErr("Please enter your work email address.");
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmed)) return setErr("Please enter a valid email address.");
    if (!password) return setErr("Please enter your password.");
    setBusy(true);
    try { await login(trimmed, password, portal); }
    catch (ex) { setErr(errText(ex)); }
    finally { setBusy(false); }
  };

  return (
    <main className="login-page">
      <div className="login-ambient" />
      <div className="login-layout">
        <section className="login-story" aria-label="About WorkBalance">
          <a href="#login" className="login-brand"><span className="login-brand-icon"><Scale size={19}/></span><span>WorkBalance</span><span className="login-brand-ai">AI</span></a>
          <div className="login-message">
            <p className="login-eyebrow"><span/><Sparkles size={13}/> Workforce intelligence</p>
            <h1>Make work feel<br/><span>more balanced.</span></h1>
            <p className="login-intro">A thoughtful view of team capacity, delivery risks, and the work that matters next.</p>
            <div className="login-capabilities"><div><Activity size={16}/><span>See workload clearly</span></div><div><ShieldCheck size={16}/><span>Surface delivery risks</span></div><div><Sparkles size={16}/><span>Act on useful signals</span></div></div>
          </div>
          <div className="login-art" aria-hidden="true"><div className="login-art-glow"/><div className="login-art-orbit login-art-orbit-one"/><div className="login-art-orbit login-art-orbit-two"/><div className="login-art-core"><span/></div><div className="login-art-caption"><span className="login-live-dot"/>Balanced work, better outcomes</div></div>
          <p className="login-footnote">A calmer way to understand work.</p>
        </section>

        <section id="login" className="login-panel">
          <div className="login-panel-top"><div className="login-panel-mark"><Lock size={17}/></div><span>SECURE WORKSPACE</span></div>
          <h2>Welcome back</h2><p className="login-subtitle">Sign in to continue to your WorkBalance workspace.</p>

          <form onSubmit={handleSubmit} className="login-form" noValidate>
            <div className="login-portal-switch" role="tablist" aria-label="Login portal">
              {PORTALS.map((opt) => { const Icon = opt.icon; const selected = portal === opt.id; return <button key={opt.id} type="button" role="tab" aria-selected={selected} onClick={() => { setPortal(opt.id); setErr(""); }} className={selected ? "selected" : ""}><Icon size={15}/>{opt.label}</button>; })}
            </div>
            <div className="login-portal-caption"><span>{activePortal.desc}</span><span className="login-access"><ShieldCheck size={13}/>Protected access</span></div>
            {err && <Alert>{err}</Alert>}
            <Field label="Work email">
              <div className="login-input-wrap"><Mail size={16}/><input type="email" autoComplete="email" className={`${inputCls} login-input`} value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@company.com" disabled={busy}/></div>
            </Field>
            <Field label="Password">
              <div className="login-input-wrap"><Lock size={16}/><input type={showPass ? "text" : "password"} autoComplete="current-password" className={`${inputCls} login-input login-password`} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Enter your password" disabled={busy}/><button type="button" aria-label={showPass ? "Hide password" : "Show password"} onClick={() => setShowPass(!showPass)} className="login-show-pass">{showPass ? <EyeOff size={16}/> : <Eye size={16}/>}</button></div>
            </Field>
            <Btn type="submit" disabled={busy} className="login-submit w-full py-3">{busy ? "Signing in…" : `Sign in as ${activePortal.id.charAt(0).toUpperCase() + activePortal.id.slice(1)}`}<ArrowUpRight size={16}/></Btn>
            <div className="login-assurance"><ShieldCheck size={14}/><p>Accounts are managed by your organization&apos;s administrator. Public registration is disabled.</p></div>
          </form>
          <p className="login-copyright">WORKBALANCE <span>·</span> WORKFORCE OPTIMIZATION</p>
        </section>
      </div>
    </main>
  );
}
