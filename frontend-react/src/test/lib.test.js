import { describe, expect, it } from "vitest";
import { computeKpis, hasCoordinates, isActive, latestIncidents, riskLevel } from "../lib/metrics.js";
import { deriveAgentSteps, extractSources } from "../lib/agents.js";

describe("metrics", () => {
  const incidents = [
    { incident_id: 1, status: "REPORTED", severity: "CRITICAL", affected_people: 100, created_at: "2026-12-01" },
    { incident_id: 2, status: "RESOLVED", severity: "LOW", affected_people: 50, created_at: "2026-12-03" },
    { incident_id: 3, status: "IN_PROGRESS", severity: "medium", affected_people: "20", created_at: "2026-12-02" },
  ];

  it("counts only active incidents and their affected people", () => {
    const kpi = computeKpis({ incidents });
    expect(kpi.activeIncidents).toBe(2);
    expect(kpi.totalIncidents).toBe(3);
    expect(kpi.peopleAffected).toBe(120);
  });

  it("computes beds, shelters and deployed resources", () => {
    const kpi = computeKpis({
      summary: { total_beds: 200, available_beds: 50 },
      shelters: [{ status: "OPEN" }, { status: "CLOSED" }, {}],
      resources: [{ quantity: 100, available_quantity: 70 }, { quantity: 10, available_quantity: 10 }],
    });
    expect(kpi.bedPercent).toBe(25);
    expect(kpi.openShelters).toBe(2); // a missing status counts as open, like the Streamlit app
    expect(kpi.resourcesDeployed).toBe(30);
    expect(kpi.registeredUnits).toBe(110);
  });

  it("does not divide by zero or go negative", () => {
    const kpi = computeKpis({ resources: [{ quantity: 5, available_quantity: 9 }] });
    expect(kpi.bedPercent).toBeNull();
    expect(kpi.resourcesDeployed).toBe(0);
    expect(computeKpis({}).activeIncidents).toBe(0);
  });

  it("maps severity to risk and sorts the latest active incidents", () => {
    expect(["CRITICAL", "high", "Medium", "LOW", "x"].map(riskLevel)).toEqual(["high", "high", "medium", "low", "unknown"]);
    expect(latestIncidents(incidents).map((i) => i.incident_id)).toEqual([3, 1]);
    expect(isActive({ status: "closed" })).toBe(false);
  });

  it("recognises usable coordinates only", () => {
    expect(hasCoordinates({ latitude: 13.08, longitude: 80.27 })).toBe(true);
    expect(hasCoordinates({ latitude: null, longitude: 80 })).toBe(false);
    expect(hasCoordinates({})).toBe(false);
  });
});

describe("agent steps", () => {
  it("is idle with no run, and running while a request is in flight", () => {
    expect(deriveAgentSteps(null, false).every((s) => s.state === "pending" && s.note === "Idle")).toBe(true);
    const running = deriveAgentSteps(null, true);
    expect(running[0].state).toBe("running");
    expect(running.slice(1).every((s) => s.state === "pending")).toBe(true);
  });

  it("describes a successful run from the response fields", () => {
    const steps = deriveAgentSteps({ research_results: [{ status: "completed" }, { status: "completed" }], blocked_results: [], analysis: "A", validation_status: "supported" }, false);
    expect(steps.map((s) => s.state)).toEqual(["done", "done", "done", "done"]);
    expect(steps[0].note).toBe("2 task(s) planned");
  });

  it("flags failures, unvalidated answers and unprocessed uploads", () => {
    const steps = deriveAgentSteps({
      research_results: [{ status: "failed" }, { status: "completed" }], blocked_results: [{}], analysis: "",
      validation_status: "partially_supported", media_evidence: [{ status: "used" }, { status: "unavailable" }],
    }, false);
    expect(steps.map((s) => s.key)).toEqual(["intake", "supervisor", "research", "analysis", "validation"]);
    expect(steps[0]).toMatchObject({ state: "warn", note: "1 file(s) not processed" });
    expect(steps[2].note).toBe("2 of 3 failed or blocked");
    expect(steps[3].state).toBe("warn");
    expect(steps[4]).toMatchObject({ state: "warn", note: "partially supported" });
  });
});

describe("sources", () => {
  it("returns file names, not local paths, without duplicates, plus used uploads", () => {
    const result = {
      research_results: [
        { evidence_context: "Evidence 1\nSource: /Users/me/data/documents/Food_assistance.txt\nScore: 1\nContent: x" },
        { evidence_context: "Source: C:\\docs\\shelter.txt\nSource: /Users/me/data/documents/Food_assistance.txt" },
      ],
      media_evidence: [{ name: "flood.png", status: "used" }, { name: "bad.mp4", status: "failed" }],
    };
    expect(extractSources(result)).toEqual(["Food_assistance.txt", "shelter.txt", "flood.png"]);
    expect(extractSources(null)).toEqual([]);
  });
});
