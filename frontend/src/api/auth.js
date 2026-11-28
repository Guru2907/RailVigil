import axiosClient from "./axiosClient.js";

// Accounts. The session is an httpOnly cookie: nothing here stores a token.
export const signup = (body) => axiosClient.post("/auth/signup", body).then((r) => r.data);
export const login = (email, password) => axiosClient.post("/auth/login", { email, password }).then((r) => r.data);
export const logout = () => axiosClient.post("/auth/logout");
export const getMe = () => axiosClient.get("/auth/me").then((r) => r.data);
export const updateMe = (fields) => axiosClient.patch("/auth/me", fields).then((r) => r.data);
export const changePassword = (currentPassword, newPassword) =>
  axiosClient.post("/auth/me/password", { current_password: currentPassword, new_password: newPassword });
export const getMyActivity = (limit = 10) => axiosClient.get("/auth/me/activity", { params: { limit } }).then((r) => r.data);

// What the public landing page may show without a login.
export const getPublicOverview = () => axiosClient.get("/public/overview").then((r) => r.data);
