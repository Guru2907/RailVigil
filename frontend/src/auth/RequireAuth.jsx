import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "./context.js";

// Every page of the working app sits behind this. Logged out: to the login
// page, which brings the person back here afterwards.
export default function RequireAuth() {
  const { status, endReason } = useAuth();
  const location = useLocation();
  if (status === "checking") {
    return (
      <div className="grid min-h-[50vh] place-items-center text-sm text-canvas-muted" role="status" aria-live="polite">
        Checking your session…
      </div>
    );
  }
  if (status === "out") {
    const next = location.pathname + location.search;
    // After a log-out there is no page to come back to; after a timeout there is.
    const to =
      endReason === "logged-out"
        ? "/login?reason=logged-out"
        : `/login?${endReason ? `reason=${endReason}&` : ""}next=${encodeURIComponent(next)}`;
    return <Navigate to={to} replace />;
  }
  return <Outlet />;
}
