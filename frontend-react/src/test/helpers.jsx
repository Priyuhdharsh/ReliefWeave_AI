import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import App from "../App.jsx";
import { AuthProvider } from "../auth/AuthContext.jsx";
import { tokenStore } from "../api/client.js";

export const USERS = {
  Coordinator: { user_id: 1, username: "coord", role: "Coordinator", hospital_id: null, is_active: true },
  Stakeholder: { user_id: 2, username: "stake", role: "Stakeholder", hospital_id: null, is_active: true },
};

export const DATA = {
  "/incidents": [
    { incident_id: 1, title: "Severe waterlogging", description: "d", location: "T. Nagar", latitude: 13.04, longitude: 80.23, severity: "CRITICAL", affected_people: 8000, status: "REPORTED", created_at: "2026-12-10T10:00:00" },
    { incident_id: 2, title: "Relief camp needed", description: "d", location: "Korattur", latitude: null, longitude: null, severity: "MEDIUM", affected_people: 420, status: "IN_PROGRESS", created_at: "2026-12-11T10:00:00" },
    { incident_id: 3, title: "Old incident", description: "d", location: "Adyar", severity: "LOW", affected_people: 999, status: "RESOLVED", created_at: "2026-11-01T10:00:00" },
  ],
  "/resources": [{ resource_id: 1, resource_name: "Water pouches", category: "Water", quantity: 1000, available_quantity: 400, location: "Depot", status: "AVAILABLE" }],
  "/hospitals": [{ hospital_id: 1, hospital_name: "City Hospital", total_beds: 2180, available_beds: 1346, status: "OPEN" }],
  "/shelters": [{ shelter_id: 1, shelter_name: "School camp", capacity: 100, occupied_count: 20, status: "OPEN" }, { shelter_id: 2, shelter_name: "Hall", capacity: 50, occupied_count: 0, status: "CLOSED" }],
  "/hospitals/summary": { total_hospitals: 1, total_beds: 2180, available_beds: 1346, occupied_beds: 834 },
  "/evaluations/ragas": {
    run: { status: "idle", progress: { done: 0, total: 0 } },
    report: { references_status: "draft", total_questions: 5, aggregate: { faithfulness: { mean: 0.93, n: 5 }, answer_relevancy: { mean: 0.95, n: 5 }, context_precision: { mean: 0.92, n: 5 }, context_recall: { mean: null, n: 0 } }, results: [] },
  },
};

export const COORDINATE_RESULT = {
  goal: "g", goal_status: "completed", validation_status: "supported", final_response: "FULL REPORT TEXT",
  analysis: "Deploy 3 rescue boats to T. Nagar.", research_results: [{ status: "completed", evidence_context: "Source: /home/x/data/Food_assistance.txt" }],
  blocked_results: [], media_evidence: [],
};

// Replaces fetch with a small router. `overrides` maps "METHOD /path" to a response.
export function mockBackend(role = "Coordinator", overrides = {}) {
  const calls = [];
  globalThis.fetch = vi.fn(async (url, init = {}) => {
    const method = init.method || "GET";
    const path = String(url).replace(/^\/api/, "").split("?")[0];
    calls.push({ method, path, init });
    const key = `${method} ${path}`;
    let status = 200;
    let body;
    if (String(url).includes("open-meteo")) body = { current: { temperature_2m: 28.4, weather_code: 65 } };
    else if (key in overrides) ({ status = 200, body } = typeof overrides[key] === "function" ? overrides[key](init) : overrides[key]);
    else if (key === "GET /auth/me") body = USERS[role];
    else if (key === "POST /auth/login") body = { access_token: "tok", token_type: "bearer", username: USERS[role].username, role };
    else if (method === "GET" && path in DATA) body = DATA[path];
    else if (key === "POST /attachments") body = { attachment_id: 7 };
    else if (key === "POST /emergency/coordinate") body = COORDINATE_RESULT;
    else { status = 404; body = { detail: "Not found" }; }
    return { status, ok: status < 400, json: async () => body };
  });
  return calls;
}

export function renderApp(route = "/", { signedIn = true } = {}) {
  if (signedIn) tokenStore.set("tok");
  return render(
    <MemoryRouter initialEntries={[route]}>
      <AuthProvider><App /></AuthProvider>
    </MemoryRouter>,
  );
}
