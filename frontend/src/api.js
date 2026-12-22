const API_BASE = (import.meta.env.VITE_API_BASE || "/api").replace(/\/+$/, "");
const TOKEN_STORAGE_KEY = "medsafe_access_token_v1";

export function getAccessToken() {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY) || "";
  } catch {
    return "";
  }
}

export function setAccessToken(token) {
  try {
    if (token) localStorage.setItem(TOKEN_STORAGE_KEY, token);
    else localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // ignore storage errors
  }
}

export class ApiError extends Error {
  constructor(message, status, detail = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function apiFetch(path, options = {}) {
  const token = getAccessToken();
  const headers = {
    ...(options.headers || {}),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: "include",
  });

  if (!res.ok) {
    let detail = null;
    let message = "Yêu cầu thất bại";
    try {
      const json = await res.json();
      detail = json?.detail;
      if (typeof detail === "string") message = detail;
      else if (detail && typeof detail.message === "string") message = detail.message;
    } catch {
      // ignore json parse error
    }
    throw new ApiError(message, res.status, detail);
  }
  return res.json();
}

export async function getHealth() {
  return apiFetch("/health");
}

export async function verifyGoogleToken(credential, signal) {
  return apiFetch("/auth/google", {
    method: "POST",
    body: JSON.stringify({ credential }),
    signal,
  });
}

export async function getAuthMe() {
  return apiFetch("/auth/me");
}

export async function logoutBackend() {
  try {
    await apiFetch("/auth/logout", { method: "POST" });
  } catch {
    // ignore logout errors
  }
  setAccessToken("");
}

export async function resolveDrugs(queries, signal) {
  return apiFetch("/resolve", {
    method: "POST",
    body: JSON.stringify({ queries }),
    signal,
  });
}

export async function resolveFromText(text, signal) {
  return apiFetch("/resolve", {
    method: "POST",
    body: JSON.stringify({ text }),
    signal,
  });
}

export async function analyzeDrugs(drugIds, includeAi = true, signal) {
  return apiFetch("/analyze", {
    method: "POST",
    body: JSON.stringify({ drug_ids: drugIds, include_ai: includeAi }),
    signal,
  });
}

export async function autocompleteDrugs(q, limit = 8, signal) {
  const params = new URLSearchParams({ q, limit: String(limit) });
  return apiFetch(`/drugs/autocomplete?${params}`, { signal });
}

export async function searchDrugs(
  { q = "", page = 1, limit = 20, drugType = "all", activeOnly = false } = {},
  signal
) {
  const params = new URLSearchParams({
    q,
    page: String(page),
    limit: String(limit),
    drug_type: drugType,
    active_only: String(activeOnly),
  });
  return apiFetch(`/drugs/search?${params}`, { signal });
}

export async function getDrugDetail(drugId, signal) {
  return apiFetch(`/drugs/${encodeURIComponent(drugId)}`, { signal });
}

export async function getIngredientInteractions(ddinterId, { level, limit = 50 } = {}, signal) {
  const params = new URLSearchParams({ limit: String(limit) });
  if (level) params.set("level", level);
  return apiFetch(`/interactions/by-ingredient/${encodeURIComponent(ddinterId)}?${params}`, {
    signal,
  });
}

// Cloud sync: Cabinet
export async function fetchCabinet() {
  return apiFetch("/cabinet");
}

export async function createCabinetProfile(name) {
  return apiFetch("/cabinet/profiles", {
    method: "POST",
    body: JSON.stringify({ name }),
  });
}

export async function addCabinetItem(item) {
  return apiFetch("/cabinet/items", {
    method: "POST",
    body: JSON.stringify(item),
  });
}

export async function updateCabinetItem(itemId, patch) {
  return apiFetch(`/cabinet/items/${encodeURIComponent(itemId)}`, {
    method: "PATCH",
    body: JSON.stringify(patch),
  });
}

export async function deleteCabinetItem(itemId) {
  return apiFetch(`/cabinet/items/${encodeURIComponent(itemId)}`, {
    method: "DELETE",
  });
}

// Cloud sync: Sessions
export async function fetchSessions() {
  return apiFetch("/sessions");
}

export async function upsertSession(session) {
  return apiFetch("/sessions", {
    method: "POST",
    body: JSON.stringify({
      id: session.id,
      title: session.title,
      pinned: Boolean(session.pinned),
      messages: session.messages || [],
    }),
  });
}

export async function deleteSessionCloud(sessionId) {
  return apiFetch(`/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
  });
}

// Billing (payOS VietQR)
export async function fetchBillingPlans() {
  return apiFetch("/billing/plans");
}

export async function createBillingOrder(planCode) {
  return apiFetch("/billing/orders", {
    method: "POST",
    body: JSON.stringify({ plan_code: planCode }),
  });
}

export async function fetchBillingOrders() {
  return apiFetch("/billing/orders");
}

export async function getBillingOrder(orderCode, verify = false) {
  const qs = verify ? "?verify=true" : "";
  return apiFetch(`/billing/orders/${orderCode}${qs}`);
}

export async function cancelBillingOrder(orderCode) {
  return apiFetch(`/billing/orders/${orderCode}/cancel`, {
    method: "POST",
  });
}

export async function confirmDemoOrder(orderCode) {
  return apiFetch(`/billing/orders/${orderCode}/confirm-demo`, {
    method: "POST",
  });
}

export async function fetchAdminOverview() {
  return apiFetch("/admin/overview");
}
