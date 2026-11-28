import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import * as api from "../api/auth.js";
import { SESSION_ENDED_EVENT } from "../api/axiosClient.js";
import { AuthContext } from "./context.js";

// Who is logged in. Asked once on load (GET /auth/me); the session itself is
// an httpOnly cookie the browser sends and the API renews while the person works.
//   endReason: why the last session ended ("expired" | "logged-out"), so the
//   login page can say so. RequireAuth puts it in the redirect.
export default function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [status, setStatus] = useState("checking");
  const [endReason, setEndReason] = useState(null);
  const navigate = useNavigate();

  const refresh = useCallback(
    () =>
      api
        .getMe()
        .then((me) => {
          setUser(me);
          setStatus("in");
          return me;
        })
        .catch(() => {
          setUser(null);
          setStatus("out");
          return null;
        }),
    []
  );

  useEffect(() => {
    refresh();
  }, [refresh]);

  // The API said the session has ended. On a page of the working app,
  // RequireAuth then sends the person to log in and back to the same page.
  useEffect(() => {
    const onEnded = () => {
      if (status !== "in") return;
      setEndReason("expired");
      setUser(null);
      setStatus("out");
    };
    window.addEventListener(SESSION_ENDED_EVENT, onEnded);
    return () => window.removeEventListener(SESSION_ENDED_EVENT, onEnded);
  }, [status]);

  const login = useCallback(async (email, password) => {
    const me = await api.login(email, password);
    setEndReason(null);
    setUser(me);
    setStatus("in");
    return me;
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } finally {
      setEndReason("logged-out");
      setUser(null);
      setStatus("out");
      // On a protected page RequireAuth redirects with the same reason; on a
      // public page there is no guard, so go to the login page here as well.
      navigate("/login?reason=logged-out", { replace: true });
    }
  }, [navigate]);

  const value = useMemo(
    () => ({ user, status, endReason, login, logout, refresh, setUser }),
    [user, status, endReason, login, logout, refresh]
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
