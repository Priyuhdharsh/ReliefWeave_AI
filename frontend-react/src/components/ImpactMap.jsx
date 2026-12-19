import { useMemo, useState } from "react";
import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { Map as MapIcon } from "lucide-react";
import Panel from "./Panel.jsx";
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

export default function ImpactMap({ incidents, shelters, hospitals, resources }) {
  const [visible, setVisible] = useState({ incidents: true, shelters: true, hospitals: true, resources: false });

  const points = useMemo(() => {
    const list = [];
    if (visible.incidents)
      incidents.filter((i) => isActive(i) && hasCoordinates(i)).forEach((i) => {
        const risk = riskLevel(i.severity);
        list.push({ id: `i${i.incident_id}`, pos: [i.latitude, i.longitude], color: RISK_COLOR[risk], radius: 11, title: i.title,
          rows: [["Severity", i.severity], ["Status", i.status], ["Location", i.location], ["People affected", i.affected_people]] });
      });
    if (visible.shelters)
      shelters.filter(hasCoordinates).forEach((s) => list.push({ id: `s${s.shelter_id}`, pos: [s.latitude, s.longitude], color: "#3ddc97", radius: 7,
        title: s.shelter_name, rows: [["Status", s.status], ["Occupied", `${s.occupied_count} / ${s.capacity}`], ["Location", s.location]] }));
    if (visible.hospitals)
      hospitals.filter(hasCoordinates).forEach((h) => list.push({ id: `h${h.hospital_id}`, pos: [h.latitude, h.longitude], color: "#35c7e8", radius: 7,
        title: h.hospital_name, rows: [["Status", h.status], ["Beds available", `${h.available_beds} / ${h.total_beds}`]] }));
    if (visible.resources)
      resources.filter(hasCoordinates).forEach((r) => list.push({ id: `r${r.resource_id}`, pos: [r.latitude, r.longitude], color: "#a78bfa", radius: 6,
        title: r.resource_name, rows: [["Category", r.category], ["Available", `${r.available_quantity} / ${r.quantity}`], ["Location", r.location]] }));
    return list;
  }, [visible, incidents, shelters, hospitals, resources]);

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
          {points.map((p) => (
            <CircleMarker key={p.id} center={p.pos} radius={p.radius} pathOptions={{ color: "#fff", weight: 1.5, fillColor: p.color, fillOpacity: 0.9 }}>
              <Popup><strong>{p.title}</strong><Detail rows={p.rows} /></Popup>
            </CircleMarker>
          ))}
        </MapContainer>

        <div className="map-controls">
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
