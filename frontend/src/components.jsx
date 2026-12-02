import React from "react";

export const Card = ({ title, action, children, className = "" }) => (
  <section className={`rounded-xl border border-slate-200 bg-white shadow-sm ${className}`}>
    {(title || action) && (
      <header className="flex items-center justify-between gap-2 border-b border-slate-100 px-5 py-3">
        <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
        {action}
      </header>
    )}
    <div className="p-5">{children}</div>
  </section>
);

export const Stat = ({ label, value, sub, tone = "blue", icon: Icon }) => {
  const tones = { blue: "bg-blue-50 text-blue-600", red: "bg-red-50 text-red-600", amber: "bg-amber-50 text-amber-600", green: "bg-emerald-50 text-emerald-600" };
  return (
    <div className="flex items-center gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      {Icon && <div className={`rounded-lg p-3 ${tones[tone]}`}><Icon size={22} /></div>}
      <div>
        <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
        <p className="text-2xl font-bold text-slate-900">{value}</p>
        {sub && <p className="text-xs text-slate-500">{sub}</p>}
      </div>
    </div>
  );
};

const badge = {
  High: "bg-red-100 text-red-700", Medium: "bg-amber-100 text-amber-700", Low: "bg-emerald-100 text-emerald-700",
  Overloaded: "bg-red-100 text-red-700", "Near capacity": "bg-amber-100 text-amber-700", Balanced: "bg-emerald-100 text-emerald-700",
  Underutilized: "bg-sky-100 text-sky-700", "Likely delayed": "bg-red-100 text-red-700", "At risk": "bg-amber-100 text-amber-700",
  "On track": "bg-emerald-100 text-emerald-700", Unassigned: "bg-red-100 text-red-700",
  blue: "bg-blue-100 text-blue-700", gray: "bg-slate-100 text-slate-600", green: "bg-emerald-100 text-emerald-700", red: "bg-red-100 text-red-700", amber: "bg-amber-100 text-amber-700",
};
export const Badge = ({ children, tone }) => (
  <span className={`inline-block whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-semibold ${badge[tone || children] || badge.gray}`}>{children}</span>
);

export const Btn = ({ variant = "primary", className = "", ...p }) => {
  const v = {
    primary: "bg-blue-600 text-white hover:bg-blue-700", green: "bg-emerald-600 text-white hover:bg-emerald-700",
    red: "bg-red-600 text-white hover:bg-red-700", ghost: "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50",
    amber: "bg-amber-500 text-white hover:bg-amber-600",
  }[variant];
  return <button {...p} className={`inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-50 ${v} ${className}`} />;
};

export const Table = ({ head, children }) => (
  <div className="overflow-x-auto">
    <table className="w-full text-left text-sm">
      <thead><tr className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">{head.map((h) => <th key={h} className="px-3 py-2 font-semibold">{h}</th>)}</tr></thead>
      <tbody className="divide-y divide-slate-100">{children}</tbody>
    </table>
  </div>
);
export const Td = ({ children, className = "" }) => <td className={`px-3 py-2.5 text-slate-700 ${className}`}>{children}</td>;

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
  return <div className={`rounded-lg border px-4 py-3 text-sm ${t}`}>{children}</div>;
};

export const Loading = ({ text = "Loading…" }) => <p className="py-10 text-center text-sm text-slate-500">{text}</p>;
export const Field = ({ label, children }) => <label className="block text-xs font-medium text-slate-600">{label}<div className="mt-1">{children}</div></label>;
export const inputCls = "w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-800 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500";
