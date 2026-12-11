const BASE = import.meta.env.VITE_API_URL || "";

export const storage = {
  get(key, fallback) {
    try {
      return JSON.parse(localStorage.getItem(key)) ?? fallback;
    } catch {
      return fallback;
    }
  },
  set(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      /* private mode: keep working without persistence */
    }
  },
};

export function errorText(detail) {
  if (Array.isArray(detail)) {
    return detail.map((d) => `${d.loc?.slice(1).join(".") || "input"}: ${d.msg}`).join("; ");
  }
  return detail || "Request failed";
}

export async function api(path, { method = "GET", body } = {}) {
  const token = storage.get("token", null);
  const response = await fetch(`${BASE}/api${path}`, {
    method,
    headers: {
      ...(body ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401 && token) window.dispatchEvent(new Event("session-expired"));
    throw new Error(errorText(data.detail));
  }
  return data;
}

export const rupees = (n) => {
  const digits = Number.isInteger(Number(n)) ? 0 : 2;
  return "₹" + Number(n).toLocaleString("en-IN", { minimumFractionDigits: digits, maximumFractionDigits: digits });
};
export const when = (iso) => new Date(iso).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
