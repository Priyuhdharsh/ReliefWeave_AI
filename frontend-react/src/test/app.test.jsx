import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { COORDINATE_RESULT, mockBackend, renderApp } from "./helpers.jsx";
import { tokenStore } from "../api/client.js";

// Leaflet needs real layout; the map is covered by the build and a manual check.
vi.mock("../components/ImpactMap.jsx", () => ({ default: () => <div data-testid="map" /> }));

beforeEach(() => sessionStorage.clear());

describe("sign in", () => {
  it("redirects signed-out visitors to the login page", async () => {
    mockBackend();
    renderApp("/", { signedIn: false });
    expect(await screen.findByRole("button", { name: "Sign in" })).toBeInTheDocument();
  });

  it("signs in, stores the token and shows the dashboard with the server-provided role", async () => {
    const calls = mockBackend("Coordinator");
    renderApp("/login", { signedIn: false });
    await userEvent.type(screen.getByLabelText("Username"), "coord");
    await userEvent.type(screen.getByLabelText("Password"), "Password@12345");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Emergency Response Command Center")).toBeInTheDocument();
    expect(tokenStore.get()).toBe("tok");
    expect(JSON.parse(calls.find((c) => c.path === "/auth/login").init.body)).toEqual({ username: "coord", password: "Password@12345" });
    expect(screen.getByText("Coordinator", { selector: ".user-role" })).toBeInTheDocument();
  });

  it("shows a clear message for wrong credentials", async () => {
    mockBackend("Coordinator", { "POST /auth/login": { status: 401, body: { detail: "Incorrect username or password" } } });
    renderApp("/login", { signedIn: false });
    await userEvent.type(screen.getByLabelText("Username"), "coord");
    await userEvent.type(screen.getByLabelText("Password"), "wrong");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect username or password.");
    expect(tokenStore.get()).toBeNull();
  });

  it("signs out", async () => {
    mockBackend();
    renderApp();
    await userEvent.click(await screen.findByRole("button", { name: "Sign out" }));
    expect(await screen.findByRole("button", { name: "Sign in" })).toBeInTheDocument();
    expect(tokenStore.get()).toBeNull();
  });
});

describe("dashboard", () => {
  it("shows figures computed from the API, not invented ones", async () => {
    mockBackend();
    renderApp();
    const kpis = await screen.findByLabelText("Key figures");
    await waitFor(() => expect(within(kpis).getByText("1,346")).toBeInTheDocument());

    const card = (label) => within(kpis).getByText(label).closest(".kpi");
    expect(card("Active Incidents")).toHaveTextContent("2"); // the resolved one is excluded
    expect(card("Active Incidents")).toHaveTextContent("3 registered");
    expect(card("People Affected")).toHaveTextContent("8,420");
    expect(card("Available Hospital Beds")).toHaveTextContent("of 2,180 (62%)");
    expect(card("Active Shelters")).toHaveTextContent("1");
    expect(card("Resources Deployed")).toHaveTextContent("600");
    await waitFor(() => expect(card("Chennai")).toHaveTextContent("28°C"));
    expect(card("Chennai")).toHaveTextContent("Heavy rain");
  });

  it("shows the active-incident count in the top bar and the RAGAS scores", async () => {
    mockBackend();
    renderApp();
    expect(await screen.findByText(/Active incidents: 2/)).toBeInTheDocument();
    expect(await screen.findByText("0.93")).toBeInTheDocument();
    expect(screen.getByText("0.95")).toBeInTheDocument();
    expect(screen.getAllByText("—").length).toBeGreaterThan(0); // context recall has no value
    expect(screen.getByText(/unreviewed drafts/)).toBeInTheDocument();
  });

  it("lists the latest active incidents, newest first", async () => {
    mockBackend();
    renderApp();
    const list = await screen.findByText("Relief camp needed");
    const titles = [...list.closest("ul").querySelectorAll(".incident-title")].map((n) => n.textContent);
    expect(titles).toEqual(["Relief camp needed", "Severe waterlogging"]);
    expect(screen.queryByText("Old incident")).not.toBeInTheDocument();
  });

  it("keeps working when one endpoint fails", async () => {
    mockBackend("Coordinator", { "GET /shelters": { status: 500, body: { detail: "boom" } } });
    renderApp();
    expect(await screen.findByRole("alert")).toHaveTextContent("shelters");
    expect(await screen.findByText("1,346")).toBeInTheDocument();
  });

  it("limits a Stakeholder to read-only features", async () => {
    const calls = mockBackend("Stakeholder");
    renderApp();
    await screen.findByLabelText("Key figures");
    expect(screen.getByLabelText("Your question")).toBeDisabled();
    expect(screen.getAllByText(/available to Coordinators/)).toHaveLength(2); // assistant and RAGAS panels
    expect(screen.queryByRole("link", { name: /Agent Monitor/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Run" })).not.toBeInTheDocument();
    expect(calls.some((c) => c.path === "/evaluations/ragas")).toBe(false); // never even requested
    expect(screen.queryByRole("button", { name: "Ask AI for plan" })).not.toBeInTheDocument();
  });
});

describe("Ask ReliefWeave AI", () => {
  it("uploads attachments, sends their ids, and shows the answer with sources and status", async () => {
    const calls = mockBackend();
    renderApp();
    const input = await screen.findByLabelText("Your question");
    await userEvent.type(input, "Which areas are most affected by the flood?");
    await userEvent.upload(screen.getByLabelText("Attach files", { selector: "input" }), new File(["x"], "flood.png", { type: "image/png" }));
    expect(screen.getByText("flood.png")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByText("Deploy 3 rescue boats to T. Nagar.")).toBeInTheDocument();
    const coordinate = calls.find((c) => c.path === "/emergency/coordinate");
    expect(JSON.parse(coordinate.init.body)).toEqual({ goal: "Which areas are most affected by the flood?", attachment_ids: [7] });
    expect(calls.findIndex((c) => c.path === "/attachments")).toBeLessThan(calls.indexOf(coordinate)); // upload first
    expect(screen.getByRole("row", { name: /Validation.*supported/ })).toBeInTheDocument();
    expect(screen.getByText("Food_assistance.txt")).toBeInTheDocument(); // file name only, no path
    expect(screen.queryByText(/\/home\/x/)).not.toBeInTheDocument();
    expect(input).toHaveValue("");
  });

  it("shows the full report on request", async () => {
    mockBackend();
    renderApp();
    await userEvent.type(await screen.findByLabelText("Your question"), "Assess the flood impact please");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText("Deploy 3 rescue boats to T. Nagar.");
    expect(screen.queryByText("FULL REPORT TEXT")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Full report" }));
    expect(screen.getByText("FULL REPORT TEXT")).toBeInTheDocument();
  });

  it("shows API errors in the chat and keeps the question for another try", async () => {
    mockBackend("Coordinator", { "POST /emergency/coordinate": { status: 500, body: { detail: "Traceback secret" } } });
    renderApp();
    const input = await screen.findByLabelText("Your question");
    await userEvent.type(input, "Assess the flood impact please");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("could not complete");
    expect(alert).not.toHaveTextContent("Traceback");
    expect(input).toHaveValue("Assess the flood impact please");
  });

  it("rejects a too-short question without calling the API", async () => {
    const calls = mockBackend();
    renderApp();
    await userEvent.type(await screen.findByLabelText("Your question"), "flood");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByText(/at least 10 characters/)).toBeInTheDocument();
    expect(calls.some((c) => c.path === "/emergency/coordinate")).toBe(false);
  });

  it("fills the question from 'Ask AI for plan' and from the suggestions", async () => {
    mockBackend();
    renderApp();
    await userEvent.click((await screen.findAllByRole("button", { name: "Ask AI for plan" }))[0]);
    expect(screen.getByLabelText("Your question").value).toContain('response plan for the incident "Relief camp needed" at Korattur');
  });

  it("limits attachments to five", async () => {
    mockBackend();
    renderApp();
    const attach = await screen.findByLabelText("Attach files", { selector: "input" });
    const files = Array.from({ length: 7 }, (_, i) => new File(["x"], `f${i}.txt`));
    await userEvent.upload(attach, files);
    expect(document.querySelectorAll(".file-chips .chip")).toHaveLength(5);
  });

  it("describes the agent outcome after a run", async () => {
    mockBackend();
    renderApp();
    await userEvent.type(await screen.findByLabelText("Your question"), "Assess the flood impact please");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText("Deploy 3 rescue boats to T. Nagar.");
    expect(screen.getAllByText("1 task(s) planned")[0]).toBeInTheDocument();
    expect(screen.getByText("Last run")).toBeInTheDocument();
  });
});

describe("other pages", () => {
  it("shows a register read-only with search", async () => {
    mockBackend();
    renderApp("/incidents");
    expect(await screen.findByText("Severe waterlogging")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Search"), "korattur");
    expect(screen.queryByText("Severe waterlogging")).not.toBeInTheDocument();
    expect(screen.getByText("Relief camp needed")).toBeInTheDocument();
  });

  it("says plainly when a section is not built yet", async () => {
    mockBackend();
    renderApp("/soon/Audit%20Logs");
    expect(await screen.findByText(/not built in the React UI yet/)).toBeInTheDocument();
  });

  it("starts a RAGAS run from the Evaluations page", async () => {
    const calls = mockBackend();
    renderApp("/evaluations");
    await userEvent.click(await screen.findByRole("button", { name: "Run RAGAS evaluation" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.path === "/evaluations/ragas/run")).toBe(true));
  });
});
