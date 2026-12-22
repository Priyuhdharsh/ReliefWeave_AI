import { Fragment, useEffect, useMemo, useState } from "react";
import { CircleMarker, MapContainer, Popup, TileLayer, Tooltip, useMap } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { Map as MapIcon } from "lucide-react";
import Panel from "./Panel.jsx";
import { agentAnswerText, mentionedIds } from "../lib/mapMatch.js";
import { HEAVY_RAIN_MM } from "../lib/weather.js";
import { RISK_LABEL, hasCoordinates, isActive, riskLevel } from "../lib/metrics.js";

const CHENNAI = [13.0827, 80.2707];
export const RISK_COLOR = { high: "#ff4d5e", medium: "#ffa24c", low: "#f5d442", unknown: "#8a9bbd" };

const LAYERS = [
  { key: "incidents", label: "Incidents", color: "#ff4d5e" },
  { key: "shelters", label: "Shelters", color: "#3ddc97" },
  { key: "hospitals", label: "Hospitals", color: "#35c7e8" },
  { key: "resources", label: "Resources", color: "#a78bfa" },
];

function Detail({ rows }) {
  return (
    <div className="popup">
      {rows.filter(([, value]) => value !== undefined && value !== null && value !== "").map(([label, value]) => (
        <div key={label}><b>{label}:</b> {String(value)}</div>
      ))}
    </div>
  );
}

// Zooms the map to the places the agents mentioned.
function FitTo({ positions }) {
  const map = useMap();
  const key = positions.map((p) => p.join(",")).join(";");
  useEffect(() => {
    if (positions.length === 0) return;
    if (positions.length === 1) map.setView(positions[0], 14);
    else map.fitBounds(positions, { padding: [40, 40], maxZoom: 14 });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, map]);
  return null;
}

const dayName = (date) => new Date(`${date}T12:00:00`).toLocaleDateString("en-IN", { weekday: "short", day: "numeric" });

function WeatherCard({ weather }) {
  if (!weather || weather.status === "loading") return <div className="map-card weather-card"><h3>Weather · Chennai</h3><div className="foot">Loading…</div></div>;
  if (weather.status === "error") return <div className="map-card weather-card"><h3>Weather · Chennai</h3><div className="foot">Weather unavailable.</div></div>;
  const { now, days, heavyRain } = weather.forecast;
  return (
    <div className="map-card weather-card">
      <h3>Weather · Chennai</h3>
      <div className="weather-now"><strong>{now.temperature}°C</strong> {now.label}</div>
      <div className="foot">Humidity {now.humidity ?? "n/a"}% · Wind {now.wind ?? "n/a"} km/h</div>
      {heavyRain && <div className="weather-alert" role="alert">Heavy rain expected (≥{HEAVY_RAIN_MM} mm in a day)</div>}
      <table className="weather-days" aria-label="3-day outlook">
        <tbody>
          {days.map((d) => (
            <tr key={d.date}>
              <th scope="row">{dayName(d.date)}</th>
              <td>{d.label}</td>
              <td>{d.min ?? "–"}–{d.max ?? "–"}°</td>
              <td>{d.rain ?? "–"} mm{d.chance !== null ? ` · ${d.chance}%` : ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="foot">Open-Meteo model, not an IMD bulletin.</div>
    </div>
  );
}

export default function ImpactMap({ incidents, shelters, hospitals, resources, agentResult = null, weather = null }) {
  const [agentOnly, setAgentOnly] = useState(false);
  const [visible, setVisible] = useState({ incidents: true, shelters: true, hospitals: true, resources: true });

  const points = useMemo(() => {
    const list = [];
    if (visible.incidents)
      incidents.filter((i) => isActive(i) && hasCoordinates(i)).forEach((i) => {
        const risk = riskLevel(i.severity);
        list.push({ id: `i${i.incident_id}`, pos: [i.latitude, i.longitude], color: RISK_COLOR[risk], radius: 11, title: i.title, terms: [i.title, i.location],
          rows: [["Severity", i.severity], ["Status", i.status], ["Location", i.location], ["People affected", i.affected_people]] });
      });
    if (visible.shelters)
      shelters.filter(hasCoordinates).forEach((s) => list.push({ id: `s${s.shelter_id}`, pos: [s.latitude, s.longitude], color: "#3ddc97", radius: 7,
        title: s.shelter_name, terms: [s.shelter_name, s.location], rows: [["Status", s.status], ["Occupied", `${s.occupied_count} / ${s.capacity}`], ["Location", s.location]] }));
    if (visible.hospitals)
      hospitals.filter(hasCoordinates).forEach((h) => list.push({ id: `h${h.hospital_id}`, pos: [h.latitude, h.longitude], color: "#35c7e8", radius: 7,
        title: h.hospital_name, terms: [h.hospital_name], rows: [["Status", h.status], ["Beds available", `${h.available_beds} / ${h.total_beds}`]] }));
    if (visible.resources)
      resources.filter(hasCoordinates).forEach((r) => list.push({ id: `r${r.resource_id}`, pos: [r.latitude, r.longitude], color: "#a78bfa", radius: 6,
        title: r.resource_name, terms: [r.resource_name, r.location], rows: [["Category", r.category], ["Available", `${r.available_quantity} / ${r.quantity}`], ["Location", r.location]] }));
    return list;
  }, [visible, incidents, shelters, hospitals, resources]);

  const answer = useMemo(() => agentAnswerText(agentResult), [agentResult]);
  const mentioned = useMemo(() => mentionedIds(points, answer), [points, answer]);
  const shown = agentOnly && mentioned.size > 0 ? points.filter((p) => mentioned.has(p.id)) : points;
  const picks = points.filter((p) => mentioned.has(p.id));

  const unplotted = incidents.filter((i) => isActive(i) && !hasCoordinates(i)).length;

  return (
    <Panel title="Chennai – Incident Map" icon={MapIcon} className="map-panel">
      <div className="map-wrap">
        <MapContainer center={CHENNAI} zoom={11} scrollWheelZoom className="map" attributionControl>
          <TileLayer
            url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
            className="dark-tiles"
            maxZoom={19}
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          />
          <FitTo positions={picks.map((p) => p.pos)} />
          {shown.map((p) => {
            const hit = mentioned.has(p.id);
            return (
              <Fragment key={p.id}>
                {hit && <CircleMarker center={p.pos} radius={p.radius + 9} className="agent-pulse" interactive={false} pathOptions={{ color: "#22d3ee", weight: 3, fill: false }} />}
                <CircleMarker center={p.pos} radius={hit ? p.radius + 2 : p.radius} pathOptions={{ color: hit ? "#22d3ee" : "#fff", weight: hit ? 3 : 1.5, fillColor: p.color, fillOpacity: agentResult && !hit ? 0.55 : 0.9 }}>
                  {hit && <Tooltip permanent direction="top" offset={[0, -10]} className="agent-label">{p.title}</Tooltip>}
                  <Popup><strong>{p.title}</strong>{hit && <div className="agent-tag">Named in the AI agents' answer</div>}<Detail rows={p.rows} /></Popup>
                </CircleMarker>
              </Fragment>
            );
          })}
        </MapContainer>

        <div className="map-controls">
          {weather && <WeatherCard weather={weather} />}
          <div className="map-card">
            <h3>Layers</h3>
            {LAYERS.map((layer) => (
              <label key={layer.key} className="check">
                <input type="checkbox" checked={visible[layer.key]} onChange={() => setVisible((v) => ({ ...v, [layer.key]: !v[layer.key] }))} />
                <span className="dot" style={{ background: layer.color }} /> {layer.label}
              </label>
            ))}
            <label className="check disabled" title="No verified flood-zone data is configured">
              <input type="checkbox" disabled /> Flood risk (not assessed)
            </label>
          </div>
          {agentResult && (
            <div className="map-card agent-card">
              <h3>AI agent response</h3>
              {picks.length > 0 ? (
                <>
                  <div>{picks.length} place(s) highlighted</div>
                  <label className="check">
                    <input type="checkbox" checked={agentOnly} onChange={() => setAgentOnly((v) => !v)} /> Show only these
                  </label>
                </>
              ) : (
                <div className="foot">No mapped place was named in the answer.</div>
              )}
            </div>
          )}
          <div className="map-card">
            <h3>Incident severity</h3>
            {["high", "medium", "low"].map((risk) => (
              <div key={risk} className="legend"><span className="swatch" style={{ background: RISK_COLOR[risk] }} /> {RISK_LABEL[risk]} risk</div>
            ))}
          </div>
        </div>
        {unplotted > 0 && <div className="map-note">{unplotted} active incident(s) have no coordinates and are not shown.</div>}
      </div>
    </Panel>
  );
}
