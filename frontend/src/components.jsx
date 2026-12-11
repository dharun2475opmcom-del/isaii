import React from "react";
import { Activity, Bell, Briefcase, CalendarDays, Flame, Gauge, HelpCircle, ListChecks, ShieldCheck, Sparkles, Users } from "lucide-react";

<<<<<<< HEAD
const CARD_ICONS = [
  [/team|employee|people|directory/i, Users], [/task|delay|deadline/i, ListChecks],
  [/risk|burnout|alert/i, Flame], [/capacity|utilization|workload/i, Gauge],
  [/report|analytics|trend|insight/i, Activity], [/project/i, Briefcase],
  [/agent|ai|recommend|optimi|intelligence/i, Sparkles], [/setting|password|security|audit/i, ShieldCheck],
  [/email|notification/i, Bell], [/schedule|calendar/i, CalendarDays], [/feedback|support|help/i, HelpCircle],
];

const cardIconFor = (title) => CARD_ICONS.find(([pattern]) => pattern.test(String(title || "")))?.[1] || Activity;

export const Card = ({ title, action, children, className = "" }) => {
  const Icon = cardIconFor(title);
  return (
  <section className={`wb-card overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-[0_2px_12px_rgba(15,23,42,0.035)] ${className}`}>
    {(title || action) && (
      <header className="flex min-h-14 items-center justify-between gap-3 border-b border-slate-100 bg-slate-50/50 px-5 py-3">
        <h3 className="flex min-w-0 items-center gap-2.5 text-sm font-semibold tracking-tight text-slate-800"><span className="wb-card-icon"><Icon size={16}/></span><span className="truncate">{title}</span></h3>
=======
export const Card = ({ title, action, children, className = "" }) => (
  <section className={`wb-card overflow-hidden rounded-2xl border border-slate-700/40 bg-slate-900/70 shadow-[0_12px_32px_rgba(0,0,0,0.13)] ${className}`}>
    {(title || action) && (
      <header className="flex min-h-14 items-center justify-between gap-3 border-b border-slate-700/40 bg-white/[0.02] px-5 py-3">
        <h3 className="text-sm font-semibold tracking-tight text-slate-100">{title}</h3>
>>>>>>> 6e8d10e6540a31da1f29c91e569e2a98dc738d7e
        {action}
      </header>
    )}
    <div className="p-5 sm:p-6">{children}</div>
  </section>
  );
};

export const Stat = ({ label, value, sub, tone = "blue", icon: Icon }) => {
  const tones = {
<<<<<<< HEAD
    blue: "bg-blue-50 text-blue-600 ring-blue-100",
    violet: "bg-violet-50 text-violet-600 ring-violet-100",
    red: "bg-red-50 text-red-600 ring-red-100",
    amber: "bg-amber-50 text-amber-600 ring-amber-100",
    green: "bg-emerald-50 text-emerald-600 ring-emerald-100",
  };
  return (
    <div className="wb-stat group relative flex min-w-0 items-start justify-between gap-3 overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-4 shadow-[0_2px_12px_rgba(15,23,42,0.035)] transition duration-200 hover:-translate-y-0.5 hover:shadow-md">
=======
    blue: "bg-blue-400/10 text-blue-300 ring-blue-300/20",
    red: "bg-red-400/10 text-red-300 ring-red-300/20",
    amber: "bg-amber-400/10 text-amber-300 ring-amber-300/20",
    green: "bg-emerald-400/10 text-emerald-300 ring-emerald-300/20",
  };
  return (
    <div className="wb-stat group relative flex min-w-0 items-start justify-between gap-3 overflow-hidden rounded-2xl border border-slate-700/40 bg-slate-900/70 p-5 shadow-[0_12px_30px_rgba(0,0,0,0.12)] transition duration-200 hover:-translate-y-0.5 hover:shadow-md">
>>>>>>> 6e8d10e6540a31da1f29c91e569e2a98dc738d7e
      <div className="min-w-0">
        <p className="text-[11px] font-bold uppercase tracking-[0.12em] text-slate-500">{label}</p>
        <p className="mt-2 text-3xl font-bold tracking-tight text-slate-100">{value}</p>
        {sub && <p className="mt-1 truncate text-xs text-slate-500">{sub}</p>}
      </div>
      {Icon && <div className={`wb-stat-icon rounded-xl p-3 ring-1 ${tones[tone]}`}><Icon size={20} /></div>}
      <svg className={`wb-stat-spark wb-stat-spark-${tone}`} viewBox="0 0 110 30" aria-hidden="true"><path d="M2 23c12 0 13-12 25-10s14 8 24 5 12-12 23-8 14 11 23 2 9-7 11-7"/></svg>
    </div>
  );
};

const badge = {
  High: "bg-red-100 text-red-700", Medium: "bg-amber-100 text-amber-700", Low: "bg-emerald-100 text-emerald-700",
  Overloaded: "bg-red-100 text-red-700", "Near capacity": "bg-amber-100 text-amber-700", Balanced: "bg-emerald-100 text-emerald-700",
  Underutilized: "bg-sky-100 text-sky-700", "Likely delayed": "bg-red-100 text-red-700", "At risk": "bg-amber-100 text-amber-700",
  "On track": "bg-emerald-100 text-emerald-700", Unassigned: "bg-red-100 text-red-700",
  blue: "bg-blue-50 text-blue-700 ring-1 ring-inset ring-blue-200/70", gray: "bg-slate-100 text-slate-600 ring-1 ring-inset ring-slate-200", green: "bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-200/70", red: "bg-red-50 text-red-700 ring-1 ring-inset ring-red-200/70", amber: "bg-amber-50 text-amber-700 ring-1 ring-inset ring-amber-200/70",
};
export const Badge = ({ children, tone }) => (
  <span className={`inline-block whitespace-nowrap rounded-full px-2.5 py-1 text-[11px] font-semibold leading-none ${badge[tone || children] || badge.gray}`}>{children}</span>
);

export const Btn = ({ variant = "primary", className = "", ...p }) => {
  const v = {
    primary: "bg-violet-600 text-white hover:bg-violet-700", green: "bg-emerald-600 text-white hover:bg-emerald-700",
    red: "bg-red-600 text-white hover:bg-red-700", ghost: "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50",
    amber: "bg-amber-500 text-white hover:bg-amber-600",
  }[variant];
  return <button {...p} className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold shadow-sm transition duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 ${v} ${className}`} />;
};

export const Table = ({ head, children }) => (
  <div className="overflow-x-auto">
    <table className="w-full text-left text-sm">
      <thead><tr className="border-b border-slate-200 bg-slate-50/80 text-[11px] uppercase tracking-[0.08em] text-slate-500">{head.map((h) => <th key={h} className="whitespace-nowrap px-3 py-3 font-bold">{h}</th>)}</tr></thead>
      <tbody className="divide-y divide-slate-100 [&>tr]:transition-colors [&>tr:hover]:bg-slate-50/70">{children}</tbody>
    </table>
  </div>
);
export const Td = ({ children, className = "" }) => <td className={`px-3 py-3 text-slate-700 ${className}`}>{children}</td>;

export const Bar = ({ value, max = 130 }) => {
  const color = value > 100 ? "bg-red-500" : value >= 85 ? "bg-amber-500" : value < 60 ? "bg-sky-500" : "bg-emerald-500";
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 w-28 rounded-full bg-slate-100"><div className={`h-2 rounded-full ${color}`} style={{ width: `${Math.min(100, (value / max) * 100)}%` }} /></div>
      <span className="w-12 text-xs font-semibold text-slate-700">{value}%</span>
    </div>
  );
};

export const Alert = ({ tone = "red", children }) => {
  const t = { red: "border-red-200 bg-red-50 text-red-800", green: "border-emerald-200 bg-emerald-50 text-emerald-800", blue: "border-blue-200 bg-blue-50 text-blue-800", amber: "border-amber-200 bg-amber-50 text-amber-800" }[tone];
  return <div className={`rounded-xl border px-4 py-3.5 text-sm leading-relaxed ${t}`}>{children}</div>;
};

export const Loading = ({ text = "Loading…" }) => <p className="py-10 text-center text-sm text-slate-500">{text}</p>;
export const Field = ({ label, children }) => <label className="block text-xs font-semibold text-slate-600">{label}<div className="mt-1.5">{children}</div></label>;
export const inputCls = "w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-800 shadow-sm transition placeholder:text-slate-400 hover:border-slate-300 focus:border-blue-500 focus:outline-none focus:ring-4 focus:ring-blue-500/10";
