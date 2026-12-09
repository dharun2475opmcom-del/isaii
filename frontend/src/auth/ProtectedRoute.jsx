import React from "react";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "./AuthContext.jsx";
import { Btn, Card, Loading } from "../components.jsx";
import Login from "../pages/Login.jsx";

export default function ProtectedRoute({ allowedRoles, children, onUnauthorizedRedirect }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <Loading text="Verifying session..." />
      </div>
    );
  }

  if (!user) {
    return <Login />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return (
      <Card title="Access Restricted">
        <div className="flex flex-col items-start gap-3 py-4 text-sm text-slate-600">
          <div className="flex items-center gap-2 font-semibold text-red-700">
            <ShieldAlert size={18} />
            <span>You do not have permission to view this page.</span>
          </div>
          <p>Your current role ({user.role}) is not authorized for this resource.</p>
          {onUnauthorizedRedirect && (
            <Btn variant="ghost" onClick={onUnauthorizedRedirect}>
              Return to your dashboard
            </Btn>
          )}
        </div>
      </Card>
    );
  }

  return children;
}
