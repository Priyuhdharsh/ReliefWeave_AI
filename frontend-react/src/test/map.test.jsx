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

import { parseForecast } from "../lib/weather.js";
const RAW = {
  current: { temperature_2m: 27.4, relative_humidity_2m: 81, wind_speed_10m: 14.2, precipitation: 0, weather_code: 61 },
  daily: { time: ["2026-12-21", "2026-12-22", "2026-12-23"], weather_code: [63, 3, 0], temperature_2m_max: [29.1, 30, 31], temperature_2m_min: [24, 25, 25],
    precipitation_sum: [70.2, 1.5, 0], precipitation_probability_max: [90, 20, 5], wind_speed_10m_max: [25, 18, 12] },
};

describe("weather on the map", () => {
  const props = { incidents: [], shelters: [], hospitals: [], resources: [] };

  it("parses the forecast and flags heavy rain at the IMD 64.5 mm threshold", () => {
    const f = parseForecast(RAW);
    expect(f.now).toMatchObject({ temperature: 27, humidity: 81, label: "Light rain" });
    expect(f.days).toHaveLength(3);
    expect(f.days[0]).toMatchObject({ label: "Rain", min: 24, max: 29, rain: 70.2, chance: 90 });
    expect(f.heavyRain).toBe(true);
    expect(parseForecast({ ...RAW, daily: { ...RAW.daily, precipitation_sum: [10, 1, 0] } }).heavyRain).toBe(false);
    expect(() => parseForecast({})).toThrow();
  });

  it("shows the current conditions, a heavy-rain alert and the 3-day outlook", () => {
    render(<ImpactMap {...props} weather={{ status: "ok", forecast: parseForecast(RAW) }} />);
    expect(screen.getByText("Weather · Chennai")).toBeInTheDocument();
    expect(screen.getByText("27°C")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Heavy rain expected");
    expect(screen.getByRole("table", { name: "3-day outlook" }).querySelectorAll("tr")).toHaveLength(3);
    expect(screen.getByText(/not an IMD bulletin/)).toBeInTheDocument();
  });

  it("degrades quietly when weather is unavailable", () => {
    render(<ImpactMap {...props} weather={{ status: "error", forecast: null }} />);
    expect(screen.getByText("Weather unavailable.")).toBeInTheDocument();
  });
});

import { weatherRequested } from "../lib/weather.js";
describe("weather is shown only when requested", () => {
  const wx = { media_type: "weather", status: "used", name: "Open-Meteo forecast - Chennai" };
  it("is requested only by a Chennai weather answer", () => {
    expect(weatherRequested(null)).toBe(false);
    expect(weatherRequested({ media_evidence: [] })).toBe(false);
    expect(weatherRequested({ media_evidence: [{ media_type: "image", status: "used", name: "Chennai.png" }] })).toBe(false);
    expect(weatherRequested({ media_evidence: [wx] })).toBe(true);
    expect(weatherRequested({ media_evidence: [{ ...wx, name: "Open-Meteo forecast - Mumbai" }] })).toBe(false);
  });
  it("draws no weather card without the weather prop", () => {
    render(<ImpactMap incidents={[]} shelters={[]} hospitals={[]} resources={[]} weather={null} />);
    expect(screen.queryByText("Weather · Chennai")).not.toBeInTheDocument();
  });
});
