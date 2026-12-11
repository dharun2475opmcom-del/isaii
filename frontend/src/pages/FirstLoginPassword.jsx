import React, { useState } from "react";
import { KeyRound, Scale } from "lucide-react";
import { api, errText } from "../api";
import { useAuth } from "../auth/AuthContext.jsx";
import { Alert, Btn, Field, inputCls } from "../components.jsx";

export default function FirstLoginPassword() {
  const { logout } = useAuth();
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [updated, setUpdated] = useState(false);

  const submit = async (event) => {
    event.preventDefault();
    setErr("");
    if (password !== confirm) {
      setErr("Passwords do not match.");
      return;
    }

    setBusy(true);
    try {
      await api.post("/auth/first-login-password", { new_password: password });
      setUpdated(true);
      setTimeout(() => logout(), 1000);
    } catch (error) {
      setErr(errText(error));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-slate-950 via-slate-900 to-blue-950 px-4 py-10">
      <div className="first-login-panel w-full max-w-md rounded-3xl border border-slate-700/50 bg-slate-900/80 p-8 text-slate-100 shadow-2xl shadow-black/30">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-blue-600 text-white">
            <Scale size={22} />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-100">WorkBalance</h1>
            <p className="text-xs text-slate-400">Secure your employee account</p>
          </div>
        </div>
        <h2 className="mb-2 flex items-center gap-2 text-lg font-bold text-slate-100">
          <KeyRound size={18} className="text-blue-600" />
          Create a new password
        </h2>
        <p className="mb-5 text-sm text-slate-300">
          Your temporary password must be replaced before you can use the application.
          Use at least 8 characters with uppercase, lowercase, a number, and a symbol.
        </p>
        {err && <div className="mb-4"><Alert>{err}</Alert></div>}
        {updated ? (
          <Alert tone="green">Password updated. Returning to sign in…</Alert>
        ) : (
          <form onSubmit={submit} className="space-y-4">
            <Field label="New password">
              <input
                type="password"
                autoComplete="new-password"
                className={`${inputCls} first-login-input`}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
                minLength={8}
                disabled={busy}
              />
            </Field>
            <Field label="Confirm new password">
              <input
                type="password"
                autoComplete="new-password"
                className={`${inputCls} first-login-input`}
                value={confirm}
                onChange={(event) => setConfirm(event.target.value)}
                required
                minLength={8}
                disabled={busy}
              />
            </Field>
            <Btn type="submit" className="w-full py-3" disabled={busy || !password || !confirm}>
              {busy ? "Updating password…" : "Update password"}
            </Btn>
          </form>
        )}
      </div>
    </div>
  );
}
