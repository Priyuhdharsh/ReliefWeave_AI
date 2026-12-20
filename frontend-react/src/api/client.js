// Thin client for the ReliefWeave FastAPI backend.
// In development, /api is proxied to the backend by Vite (see vite.config.js).

const BASE = (import.meta.env.VITE_API_BASE_URL ?? "/api").replace(/\/$/, "");
const TOKEN_KEY = "rw_token";

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

// sessionStorage (not localStorage): the sign-in ends when the tab is closed.
export const tokenStore = {
  get: () => sessionStorage.getItem(TOKEN_KEY),
  set: (token) => sessionStorage.setItem(TOKEN_KEY, token),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
};

let onUnauthorized = () => {};
export function setUnauthorizedHandler(handler) {
  onUnauthorized = handler || (() => {});
}

function messageFor(status, payload) {
  // Server errors always show a generic message, whatever text the server sent.
  if (status >= 500) return "The server could not complete the request. Please try again later.";
  // Otherwise only plain-text details are shown; validation lists are not.
  if (payload && typeof payload.detail === "string") return payload.detail;
  if (status === 403) return "You do not have permission to do that.";
  if (status === 404) return "Not found.";
  return "The request was rejected.";
}

async function request(path, { method = "GET", json, form, params, auth = true, timeoutMs = 30000, signal } = {}) {
  const headers = {};
  if (auth) {
    const token = tokenStore.get();
    if (!token) {
      onUnauthorized();
      throw new ApiError(401, "Your session has expired. Please sign in again.");
    }
    headers.Authorization = `Bearer ${token}`;
  }

  let body;
  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(json);
  } else if (form) {
    body = form; // the browser sets the multipart boundary
  }

  const query = params ? `?${new URLSearchParams(params)}` : "";
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  if (signal) signal.addEventListener("abort", () => controller.abort(), { once: true });

  let response;
  try {
    response = await fetch(`${BASE}${path}${query}`, { method, headers, body, signal: controller.signal });
  } catch (error) {
    if (error.name === "AbortError") throw new ApiError(0, "The request timed out. Please try again.");
    throw new ApiError(0, "Cannot connect to the ReliefWeave API. Check that the backend is running.");
  } finally {
    clearTimeout(timer);
  }

  let payload = null;
  if (response.status !== 204) {
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
  }

  if (response.status === 401 && auth) {
    tokenStore.clear();
    onUnauthorized();
    throw new ApiError(401, "Your session is no longer valid. Please sign in again.");
  }
  if (!response.ok) throw new ApiError(response.status, messageFor(response.status, payload));
  return payload;
}

export const api = {
  login: (username, password) =>
    request("/auth/login", { method: "POST", json: { username, password }, auth: false }),
  me: () => request("/auth/me"),
  list: (path) => request(path),
  hospitalSummary: () => request("/hospitals/summary"),
  uploadAttachment: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/attachments", { method: "POST", form, timeoutMs: 120000 });
  },
  coordinate: (goal, attachmentIds = []) =>
    request("/emergency/coordinate", {
      method: "POST",
      json: { goal, attachment_ids: attachmentIds },
      // A run plans tasks, researches each (with retries), analyses and validates: it can take minutes.
      timeoutMs: 600000,
    }),
  create: (path, json) => request(path, { method: "POST", json }),
  update: (path, json) => request(path, { method: "PATCH", json }),
  remove: (path) => request(path, { method: "DELETE" }),
  reviewRecommendation: (goal, decision, note) =>
    request("/emergency/review", { method: "POST", json: { goal: goal.slice(0, 500), decision, ...(note ? { note } : {}) } }),
  audit: (params) => request("/audit", { params }),
  systemStatus: () => request("/system/status"),
  myPermissions: () => request("/me/permissions"),
  attachments: () => request("/attachments"),
  indexAttachment: (id) => request(`/attachments/${id}/index`, { method: "POST", timeoutMs: 180000 }),
  removeIndex: (id) => request(`/attachments/${id}/index`, { method: "DELETE" }),
  evidenceIndex: () => request("/evidence/index"),
  evidenceSearch: (query, modality) =>
    request("/evidence/search", { method: "POST", json: { query, top_k: 5, ...(modality ? { modality } : {}) }, timeoutMs: 60000 }),
  graphSummary: () => request("/knowledge-graph"),
  graphExport: (limit = 60) => request("/knowledge-graph/export", { params: { limit } }),
  graphNode: (id) => request(`/knowledge-graph/node/${encodeURIComponent(id).replace(/%3A/g, ":")}`),
  graphQuery: (question, hops, generateAnswer) =>
    request("/knowledge-graph/query", {
      method: "POST",
      json: { question, hops, generate_answer: generateAnswer },
      timeoutMs: generateAnswer ? 90000 : 30000,
    }),
  graphRebuild: () => request("/knowledge-graph/rebuild", { method: "POST" }),
  ragas: () => request("/evaluations/ragas"),
  runRagas: () => request("/evaluations/ragas/run", { method: "POST", json: {} }),
};
