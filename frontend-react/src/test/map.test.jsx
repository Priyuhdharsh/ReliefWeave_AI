import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import ImpactMap from "../components/ImpactMap.jsx";
import { DATA } from "./helpers.jsx";

// jsdom has no layout, so this only checks that the real map component mounts and that
// its controls and notes behave. How it looks must be checked in a browser.
describe("ImpactMap", () => {
  const props = { incidents: DATA["/incidents"], shelters: DATA["/shelters"], hospitals: DATA["/hospitals"], resources: DATA["/resources"] };

  it("mounts with the real Leaflet map and shows layers and the severity legend", () => {
    const { container } = render(<ImpactMap {...props} />);
    expect(container.querySelector(".leaflet-container")).toBeInTheDocument();
    for (const name of ["Incidents", "Shelters", "Hospitals", "Resources"]) expect(screen.getByLabelText(new RegExp(name))).toBeInTheDocument();
    expect(screen.getByText("High risk")).toBeInTheDocument();
    expect(screen.getByLabelText(/Flood risk/)).toBeDisabled(); // no verified flood-zone data exists
  });

  it("tells the user when active incidents have no coordinates", () => {
    render(<ImpactMap {...props} />);
    expect(screen.getByText(/1 active incident\(s\) have no coordinates/)).toBeInTheDocument();
  });

  it("toggles layers without errors and copes with empty data", async () => {
    render(<ImpactMap incidents={[]} shelters={[]} hospitals={[]} resources={[]} />);
    await userEvent.click(screen.getByLabelText(/Incidents/));
    await userEvent.click(screen.getByLabelText(/Resources/));
    expect(screen.queryByText(/no coordinates/)).not.toBeInTheDocument();
  });
});
