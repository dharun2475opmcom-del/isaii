import axios from "axios";

export const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || "http://localhost:8000/api", timeout: 60000 });

// Turns any axios error into a readable string (+ rule violations when present)
export const errText = (e) => {
  const d = e?.response?.data;
  if (!d) return e?.message === "Network Error" ? "Cannot reach the backend. Is FastAPI running on port 8000?" : e?.message || "Error";
  const list = d.errors?.length ? " – " + d.errors.join("; ") : "";
  return (typeof d.detail === "string" ? d.detail : JSON.stringify(d.detail)) + list;
};
