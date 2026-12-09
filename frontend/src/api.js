import axios from "axios";

const BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000/api";

// Keep short-lived access tokens strictly in memory (never localStorage/sessionStorage).
let accessToken = null;
let refreshPromise = null;
let onUnauthorized = null;

export const setAccessToken = (token) => {
  accessToken = token || null;
};

export const getAccessToken = () => accessToken;

export const setUnauthorizedHandler = (fn) => {
  onUnauthorized = fn;
};

export const getCookie = (name) => {
  const match = document.cookie.match(new RegExp("(?:^|; )" + name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "=([^;]*)"));
  return match ? decodeURIComponent(match[1]) : "";
};

export const api = axios.create({
  baseURL: BASE_URL,
  timeout: 60000,
  withCredentials: true,
});

api.interceptors.request.use((config) => {
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`;
  }
  const csrf = getCookie("wb_csrf_token");
  if (csrf) {
    config.headers["X-CSRF-Token"] = csrf;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error?.config;
    const status = error?.response?.status;
    const url = original?.url || "";
    const isAuthEndpoint = url.includes("/auth/login") || url.includes("/auth/refresh") || url.includes("/auth/logout");

    if (status === 401 && original && !original._retry && !isAuthEndpoint) {
      original._retry = true;
      try {
        if (!refreshPromise) {
          refreshPromise = api
            .post("/auth/refresh")
            .then((res) => {
              setAccessToken(res.data.access_token);
              return res.data;
            })
            .finally(() => {
              refreshPromise = null;
            });
        }
        await refreshPromise;
        return api(original);
      } catch (refreshErr) {
        setAccessToken(null);
        if (onUnauthorized) onUnauthorized();
        return Promise.reject(refreshErr);
      }
    }
    return Promise.reject(error);
  }
);

export const errText = (e) => {
  const d = e?.response?.data;
  if (!d) return e?.message === "Network Error" ? "Cannot reach the backend. Is FastAPI running on port 8000?" : e?.message || "Error";
  const list = d.errors?.length ? " – " + d.errors.join("; ") : "";
  return (typeof d.detail === "string" ? d.detail : JSON.stringify(d.detail)) + list;
};
