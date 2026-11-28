import axios from "axios";

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api";

// withCredentials: the login lives in an httpOnly cookie set by the API, so
// every request has to send it (and accept the renewed one it sends back).
const axiosClient = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
});

// A 401 from the working app means the session has ended (idle for 30
// minutes, logged out elsewhere, password changed). The auth provider listens
// for this event and sends the person to the login page. Answers from the
// account routes themselves (a wrong password) are left to the form.
export const SESSION_ENDED_EVENT = "railvigil:session-ended";

axiosClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const url = error.config?.url || "";
    const accountRoute = url.startsWith("/auth/") || url.startsWith("/public/");
    if (error.response?.status === 401 && !accountRoute) {
      window.dispatchEvent(new CustomEvent(SESSION_ENDED_EVENT, { detail: error.response.data?.detail }));
    }
    return Promise.reject(error);
  }
);

export default axiosClient;
