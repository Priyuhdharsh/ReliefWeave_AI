import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { COORDINATE_RESULT, mockBackend, renderApp } from "./helpers.jsx";
import { buildReport, reportToMarkdown } from "../pages/Reports.jsx";

vi.mock("../components/ImpactMap.jsx", () => ({ default: () => <div data-testid="map" /> }));
beforeEach(() => sessionStorage.clear());

const STATUS = {
  llm: { provider: "openai", model: "gpt-4.1-mini", api_key_configured: true },
  embedding: { provider: "openai", model: "text-embedding-3-small" },
  retrieval: { semantic_weight: 0.6, bm25_weight: 0.4, k_semantic: 5, k_sparse: 5, crag_max_retries: 2 },
  mcp: { server_name: "ReliefWeave-MCP", transport: "stdio", catalog: [{ name: "search_emergency_knowledge", kind: "tool", description: "Hybrid search" }] },
  data: { incidents: 3, hospitals: 1, indexed_evidence_chunks: 0 },
};

describe("no more placeholder pages in the sidebar", () => {
  it.each([
    ["/ai-assistant", "AI Assistant"], ["/agent-monitor", "Agent Monitor"], ["/rag-pipeline", "RAG Pipeline"],
    ["/reports", "Reports"], ["/settings", "Settings"], ["/audit-logs", "Audit Logs"], ["/mcp-tools", "MCP Tools"],
  ])("%s renders a real page", async (route, title) => {
    mockBackend("Coordinator", { "GET /system/status": { body: STATUS }, "GET /audit": { body: [] }, "GET /me/permissions": { body: { role: "Coordinator", permissions: ["ai:use"] } } });
    renderApp(route);
    expect(await screen.findByRole("heading", { level: 2, name: title })).toBeInTheDocument();
    expect(screen.queryByText(/not built in the React UI yet/)).not.toBeInTheDocument();
  });
});

describe("AI assistant", () => {
  it("runs a goal, shows a short answer with agent status and detail links, and no approval", async () => {
    mockBackend("Coordinator");
    renderApp("/ai-assistant");
    await userEvent.type(await screen.findByLabelText("Your question"), "Coordinate boats for T. Nagar flooding");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByText("Deploy 3 rescue boats to T. Nagar.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Agent trace" })).toHaveAttribute("href", "/agent-monitor");
    expect(screen.getByRole("table", { name: "Agent status" })).toBeInTheDocument();
  });

  it("keeps the last run visible in the Agent Monitor", async () => {
    mockBackend("Coordinator", { "POST /emergency/coordinate": { body: { ...COORDINATE_RESULT, goal: "Boats goal", research_results: [{ task_id: "T1", task: "Find boats", status: "completed", evidence_status: "supported", acceptance_status: "accepted", evidence_context: "" }] } } });
    renderApp("/ai-assistant");
    await userEvent.type(await screen.findByLabelText("Your question"), "Coordinate boats for T. Nagar flooding");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText("Deploy 3 rescue boats to T. Nagar.");
    await userEvent.click(screen.getByRole("link", { name: "Agent Monitor" }));
    expect(await screen.findByText("Find boats")).toBeInTheDocument();
    expect(screen.getByText("Boats goal")).toBeInTheDocument();
  });
});

describe("audit logs and settings", () => {
  it("lists audit entries and filters by user", async () => {
    const calls = mockBackend("Coordinator", { "GET /audit": { body: [{ audit_id: 1, created_at: "2026-12-20T10:00:00", username: "coord", role: "Coordinator", action: "recommendation.approved", method: "POST", path: "/emergency/review", status_code: 200, detail: "Goal: boats" }] } });
    renderApp("/audit-logs");
    expect(await screen.findByText("recommendation.approved", { selector: "td" })).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Username"), "coord");
    await waitFor(() => expect(calls.some((c) => c.path === "/audit")).toBe(true));
  });

  it("shows system configuration without any secret", async () => {
    mockBackend("Coordinator", { "GET /system/status": { body: STATUS }, "GET /me/permissions": { body: { role: "Coordinator", permissions: ["ai:use", "audit:read"] } } });
    renderApp("/settings");
    expect(await screen.findByText("gpt-4.1-mini (openai)")).toBeInTheDocument();
    expect(screen.getByText("Configured")).toBeInTheDocument();
    expect(screen.getByText("audit:read")).toBeInTheDocument();
  });

  it("limits non-coordinators to their own account", async () => {
    mockBackend("Stakeholder", { "GET /me/permissions": { body: { role: "Stakeholder", permissions: ["dashboard:read"] } } });
    renderApp("/settings");
    expect(await screen.findByText("dashboard:read")).toBeInTheDocument();
    expect(screen.queryByText("System configuration")).not.toBeInTheDocument();
  });
});

describe("reports", () => {
  const data = {
    incidents: [{ incident_id: 1, title: "Flood", location: "A", severity: "HIGH", affected_people: 100, status: "REPORTED", created_at: "2026-12-01" }],
    resources: [{ resource_id: 1, resource_name: "Water", quantity: 100, available_quantity: 10, location: "Depot" }],
    shelters: [{ shelter_id: 1, shelter_name: "Camp", capacity: 100, occupied_count: 90, status: "OPEN" }],
    hospitals: [], summary: { total_beds: 10, available_beds: 4 },
  };
  it("builds a report from the registers and flags problems", () => {
    const report = buildReport(data, new Date("2026-12-20T10:00:00"));
    const markdown = reportToMarkdown(report);
    expect(markdown).toContain("Active incidents: 1 of 1");
    expect(markdown).toContain("HIGH: 1");
    expect(markdown).toContain("Low stock: Water (10 of 100)");
    expect(markdown).toContain("Shelter nearly full: Camp (90 of 100)");
  });
  it("renders for a stakeholder", async () => {
    mockBackend("Stakeholder");
    renderApp("/reports");
    expect(await screen.findByLabelText("Situation report")).toBeInTheDocument();
  });
});

describe("operations registers", () => {
  it("creates an incident from the form", async () => {
    const calls = mockBackend("Coordinator", { "POST /incidents": { status: 201, body: { incident_id: 9 } } });
    renderApp("/incidents");
    await userEvent.click(await screen.findByRole("button", { name: "Add incident" }));
    const form = screen.getByRole("form", { name: "New incident" });
    await userEvent.type(within(form).getByLabelText(/^Title/), "Bridge collapse");
    await userEvent.type(within(form).getByLabelText(/^Description/), "Main bridge is closed");
    await userEvent.type(within(form).getByLabelText(/^Location/), "Adyar");
    await userEvent.selectOptions(within(form).getByLabelText(/^Severity/), "HIGH");
    await userEvent.click(within(form).getByRole("button", { name: "Save" }));
    expect(await screen.findByText("Created incident.")).toBeInTheDocument();
    const body = JSON.parse(calls.find((c) => c.method === "POST" && c.path === "/incidents").init.body);
    expect(body).toMatchObject({ title: "Bridge collapse", location: "Adyar", severity: "HIGH", affected_people: 0, status: "REPORTED" });
    expect(body).not.toHaveProperty("latitude");
  });

  it("edits a hospital through the singular endpoint", async () => {
    const calls = mockBackend("Coordinator", { "PATCH /hospital/1": { body: { hospital_id: 1 } } });
    renderApp("/hospitals");
    await userEvent.click(await screen.findByRole("button", { name: "Edit" }));
    const form = screen.getByRole("form", { name: "Edit hospital" });
    const beds = within(form).getByLabelText(/^Available beds/);
    await userEvent.clear(beds);
    await userEvent.type(beds, "1200");
    await userEvent.click(within(form).getByRole("button", { name: "Save" }));
    await screen.findByText("Saved hospital.");
    expect(JSON.parse(calls.find((c) => c.method === "PATCH").init.body)).toMatchObject({ available_beds: 1200, total_beds: 2180 });
  });

  it("deletes only after confirmation", async () => {
    const calls = mockBackend("Coordinator", { "DELETE /shelters/1": { body: { message: "ok" } } });
    const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    renderApp("/shelters");
    const row = (await screen.findByText("School camp")).closest("tr");
    await userEvent.click(within(row).getByRole("button", { name: "Delete" }));
    expect(calls.some((c) => c.method === "DELETE")).toBe(false);
    await userEvent.click(within(row).getByRole("button", { name: "Delete" }));
    expect(await screen.findByText("Deleted shelter.")).toBeInTheDocument();
    confirm.mockRestore();
  });

  it("shows the server's message when a save is rejected", async () => {
    mockBackend("Coordinator", { "POST /resources": { status: 400, body: { detail: "Available quantity cannot exceed quantity." } } });
    renderApp("/resources");
    await userEvent.click(await screen.findByRole("button", { name: "Add resource" }));
    const form = screen.getByRole("form", { name: "New resource" });
    await userEvent.type(within(form).getByLabelText(/^Resource name/), "Blankets");
    await userEvent.type(within(form).getByLabelText(/^Category/), "Shelter");
    await userEvent.type(within(form).getByLabelText(/^Quantity/), "5");
    await userEvent.type(within(form).getByLabelText(/^Available quantity/), "9");
    await userEvent.type(within(form).getByLabelText(/^Location/), "Depot");
    await userEvent.click(within(form).getByRole("button", { name: "Save" }));
    expect(await within(form).findByRole("alert")).toHaveTextContent("cannot exceed");
  });

  it("hides write buttons from a stakeholder", async () => {
    mockBackend("Stakeholder");
    renderApp("/incidents");
    await screen.findByText("Severe waterlogging");
    expect(screen.queryByRole("button", { name: /^Add/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Edit" })).not.toBeInTheDocument();
  });
});

import { parseAnalysis } from "../lib/markdown.js";
describe("parseAnalysis", () => {
  it("splits pipe tables from prose", () => {
    const { tables, prose } = parseAnalysis("Send boats now.\n| Priority | Item |\n|---|---|\n| 1 | **Boats** |\n| 2 | Food |\nGaps: none");
    expect(prose).toBe("Send boats now. Gaps: none");
    expect(tables[0].head).toEqual(["Priority", "Item"]);
    expect(tables[0].rows).toEqual([["1", "Boats"], ["2", "Food"]]);
  });
});

describe("Needs attention table", () => {
  it("lists blocked and weak tasks with the reason", async () => {
    mockBackend("Coordinator", { "POST /emergency/coordinate": { body: { ...COORDINATE_RESULT, research_results: [{ task_id: "T1", task: "Find boats", status: "completed", evidence_status: "partially_supported", acceptance_status: "satisfied", evidence_context: "" }], blocked_results: [{ task_id: "T2", task: "Assign crews", status: "blocked", evidence_status: "not_found", acceptance_status: "not_assessed", result: "Task was blocked because prerequisite task(s) did not produce supported evidence: ['T1']." }] } } });
    renderApp("/ai-assistant");
    await userEvent.type(await screen.findByLabelText("Your question"), "Coordinate boats for T. Nagar flooding");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    const table = await screen.findByRole("table", { name: "Needs attention" });
    expect(table).toHaveTextContent("Blocked");
    expect(table).toHaveTextContent("Weak evidence");
    expect(table).toHaveTextContent("prerequisite");
  });
});

import { agentAnswerText, mentionedIds } from "../lib/mapMatch.js";
describe("mentionedIds", () => {
  const points = [
    { id: "s1", terms: ["T. Nagar Relief Camp", "T. Nagar"] },
    { id: "h1", terms: ["Rajiv Gandhi Hospital"] },
    { id: "i1", terms: ["Flooding", "Chennai"] },
    { id: "r1", terms: ["Boats", "Adyar"] },
  ];
  it("highlights records named in the answer as whole phrases, ignoring generic terms", () => {
    const text = agentAnswerText({ analysis: "Send boats to T. Nagar; Rajiv Gandhi Hospital has beds in Chennai.", research_results: [] });
    expect([...mentionedIds(points, text)].sort()).toEqual(["h1", "r1", "s1"]);
  });
  it("matches nothing for an empty answer", () => {
    expect(mentionedIds(points, "").size).toBe(0);
  });
});
