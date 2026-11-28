import { createContext, useContext } from "react";

// { user, status: "checking" | "in" | "out", login, logout, refresh, setUser }
export const AuthContext = createContext(null);

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside <AuthProvider>");
  return value;
}
