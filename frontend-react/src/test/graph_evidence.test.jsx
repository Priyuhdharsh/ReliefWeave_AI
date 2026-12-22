import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { mockBackend, renderApp } from "./helpers.jsx";
import { layout } from "../components/GraphView.jsx";

beforeEach(() => sessionStorage.clear());

const SUMMARY = { node_count: 3, edge_count: 2, nodes_by_type: { incident: 1, hospital: 1, location: 1 }, edges_by_relation: { NEAR: 1 } };
const OVERVIEW = {
  nodes: [
    { id: "incident:1", type: "incident", label: "Incident #1: Flood", summary: "Flood summary" },
    { id: "hospital:1", type: "hospital", label: "City Hospital", summary: "Hospital summary" },
  ],
  edges: [{ source: "incident:1", target: "hospital:1", relation: "NEAR", weight: 0.8, distance_km: 2.1 }],
};
const QUERY = {
  question: "q", seeds: [{ id: "incident:1", label: "Incident #1: Flood", type: "incident", match: 1 }],
  nodes: [
    { ref: "N1", id: "incident:1", type: "incident", label: "Incident #1: Flood", summary: "Incident #1 Flood summary", is_seed: true, score: 1 },
    { ref: "N2", id: "hospital:1", type: "hospital", label: "City Hospital", summary: "Hospital summary", is_seed: false, score: 0.4 },
  ],
  facts: [{ ref: "R1", source: "incident:1", target: "hospital:1", relation: "NEAR", text: "Incident #1 —NEAR (2.1 km)→ City Hospital" }],
  passages: [], context: "x", answer: null,
};
const GRAPH = {
  "GET /knowledge-graph": { body: SUMMARY },
  "GET /knowledge-graph/export": { body: OVERVIEW },
  "POST /knowledge-graph/query": { body: QUERY },
  "GET /knowledge-graph/node/incident:1": { body: { id: "incident:1", label: "Incident #1: Flood", summary: "Flood summary", neighbors: [{ id: "hospital:1", label: "City Hospital", relation: "NEAR", direction: "out", distance_km: 2.1 }] } },
};

describe("layout", () => {
  it("places every node and keeps a single seed in the centre", () => {
    const pos = layout([{ id: "a", is_seed: true }, { id: "b" }, { id: "c" }]);
    expect(Object.keys(pos)).toEqual(["a", "b", "c"]);
    expect(pos.a).toEqual({ x: 210, y: 210 });
  });
});

describe("knowledge graph page", () => {
  it("shows the overview and graph size", async () => {
    mockBackend("Stakeholder", GRAPH);
    renderApp("/knowledge-graph");
    expect(await screen.findByText("3 nodes")).toBeInTheDocument();
    expect(await screen.findByRole("img", { name: /2 nodes and 1 relationships/ })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Rebuild graph" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/cited answer/)).not.toBeInTheDocument();
  });

  it("asks a question and lists entities and numbered relationships", async () => {
    const calls = mockBackend("Coordinator", GRAPH);
    renderApp("/knowledge-graph");
    await screen.findByText("3 nodes");
    await userEvent.type(screen.getByLabelText("Question"), "Which hospitals are near incident #1?");
    await userEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText(/Incident #1 —NEAR \(2.1 km\)→ City Hospital/)).toBeInTheDocument();
    expect(screen.getByText("[N2]")).toBeInTheDocument();
    const body = JSON.parse(calls.find((c) => c.path === "/knowledge-graph/query").init.body);
    expect(body).toEqual({ question: "Which hospitals are near incident #1?", hops: 2, generate_answer: false });
  });

  it("shows the AI answer only when asked for, and a hint when nothing matches", async () => {
    mockBackend("Coordinator", { ...GRAPH, "POST /knowledge-graph/query": { body: { ...QUERY, answer: "City Hospital is 2.1 km away [R1]." } } });
    renderApp("/knowledge-graph");
    await screen.findByText("3 nodes");
    await userEvent.type(screen.getByLabelText("Question"), "hospital near flood");
    await userEvent.click(screen.getByLabelText(/cited answer/));
    await userEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("City Hospital is 2.1 km away [R1].")).toBeInTheDocument();
  });

  it("explains an empty match", async () => {
    mockBackend("Coordinator", { ...GRAPH, "POST /knowledge-graph/query": { body: { ...QUERY, seeds: [], nodes: [], facts: [] } } });
    renderApp("/knowledge-graph");
    await screen.findByText("3 nodes");
    await userEvent.type(screen.getByLabelText("Question"), "capital of France");
    await userEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText(/Nothing in the graph matched/)).toBeInTheDocument();
  });

  it("shows an error from the server", async () => {
    mockBackend("Coordinator", { "GET /knowledge-graph": { status: 403, body: { detail: "You do not have permission to perform this action" } }, "GET /knowledge-graph/export": { body: OVERVIEW } });
    renderApp("/knowledge-graph");
    expect(await screen.findByRole("alert")).toHaveTextContent("permission");
  });
});

const FILES = [
  { attachment_id: 1, original_name: "street.jpg", media_type: "image" },
  { attachment_id: 2, original_name: "report.pdf", media_type: "document" },
];
const EVIDENCE = {
  "GET /attachments": { body: FILES },
  "GET /evidence/index": { body: [{ attachment_id: 1, chunks: 1, stale: false }] },
};

describe("evidence search page", () => {
  it("searches and shows modality, locator and the trust label", async () => {
    const calls = mockBackend("Stakeholder", { ...EVIDENCE, "POST /evidence/search": { body: {
      query: "q", trust: "AI-extracted from an uploaded file; unverified",
      results: [{ chunk_id: 9, attachment_id: 2, name: "report.pdf", modality: "document", locator: "page 3", text: "Camp holds 300 people", score: 0.71 }],
    } } });
    renderApp("/evidence-search");
    await screen.findByText("street.jpg");
    await userEvent.type(screen.getByLabelText("Search query"), "camp capacity");
    await userEvent.selectOptions(screen.getByLabelText("Type"), "document");
    await userEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText("Camp holds 300 people")).toBeInTheDocument();
    expect(screen.getByText("page 3")).toBeInTheDocument();
    expect(screen.getByText(/unverified/)).toBeInTheDocument();
    expect(JSON.parse(calls.find((c) => c.path === "/evidence/search").init.body)).toEqual({ query: "camp capacity", top_k: 5, modality: "document" });
  });

  it("hides index controls and upload from a Stakeholder", async () => {
    mockBackend("Stakeholder", EVIDENCE);
    renderApp("/evidence-search");
    await screen.findByText("street.jpg");
    expect(screen.queryByRole("button", { name: "Index" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Upload file" })).not.toBeInTheDocument();
    expect(screen.getByText("Indexed · 1 part")).toBeInTheDocument();
    expect(screen.getByText("Not indexed")).toBeInTheDocument();
  });

  it("lets a Coordinator index a file and refreshes its state", async () => {
    let indexed = false;
    const calls = mockBackend("Coordinator", {
      "GET /attachments": { body: FILES },
      "GET /evidence/index": () => ({ body: indexed ? [{ attachment_id: 1, chunks: 1, stale: false }, { attachment_id: 2, chunks: 4, stale: false }] : [{ attachment_id: 1, chunks: 1, stale: false }] }),
      "POST /attachments/2/index": () => { indexed = true; return { body: { attachment_id: 2, chunks: 4, note: null } }; },
    });
    renderApp("/evidence-search");
    const row = (await screen.findByText("report.pdf")).closest("tr");
    await userEvent.click(within(row).getByRole("button", { name: "Index" }));
    expect(await screen.findByText("Indexed report.pdf: 4 searchable part(s).")).toBeInTheDocument();
    await waitFor(() => expect(within(row).getByText("Indexed · 4 parts")).toBeInTheDocument());
    expect(calls.some((c) => c.method === "POST" && c.path === "/attachments/2/index")).toBe(true);
  });

  it("shows the server's message when indexing fails", async () => {
    mockBackend("Coordinator", { ...EVIDENCE, "POST /attachments/2/index": { status: 422, body: { detail: "No readable text was found in this document." } } });
    renderApp("/evidence-search");
    const row = (await screen.findByText("report.pdf")).closest("tr");
    await userEvent.click(within(row).getByRole("button", { name: "Index" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("No readable text");
  });
});

describe("navigation", () => {
  it("shows the new pages to the right roles", async () => {
    mockBackend("Stakeholder", EVIDENCE);
    renderApp("/evidence-search");
    await screen.findByText("street.jpg");
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(within(nav).getByText("Knowledge Graph")).toBeInTheDocument();
    expect(within(nav).getByText("Evidence Search")).toBeInTheDocument();
  });
});
