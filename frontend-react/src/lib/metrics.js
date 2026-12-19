// Pure helpers that turn API records into dashboard numbers.

const CLOSED = new Set(["RESOLVED", "CLOSED"]);

export const isActive = (incident) => !CLOSED.has(String(incident.status || "").toUpperCase());

export function riskLevel(severity) {
  const value = String(severity || "").toUpperCase();
  if (value === "CRITICAL" || value === "HIGH") return "high";
  if (value === "MEDIUM") return "medium";
  if (value === "LOW") return "low";
  return "unknown";
}

export const RISK_LABEL = { high: "High", medium: "Medium", low: "Low", unknown: "Unknown" };

const sum = (items, pick) => items.reduce((total, item) => total + (Number(pick(item)) || 0), 0);

export function computeKpis({ incidents = [], summary = {}, shelters = [], resources = [] }) {
  const active = incidents.filter(isActive);
  const totalBeds = Number(summary.total_beds) || 0;
  const availableBeds = Number(summary.available_beds) || 0;
  const openShelters = shelters.filter((s) => String(s.status || "OPEN").toUpperCase() === "OPEN");
  const registeredUnits = sum(resources, (r) => r.quantity);
  const availableUnits = sum(resources, (r) => r.available_quantity);

  return {
    activeIncidents: active.length,
    totalIncidents: incidents.length,
    peopleAffected: sum(active, (i) => i.affected_people),
    availableBeds,
    totalBeds,
    bedPercent: totalBeds ? Math.round((availableBeds / totalBeds) * 100) : null,
    openShelters: openShelters.length,
    totalShelters: shelters.length,
    // Units that are registered but no longer available.
    resourcesDeployed: Math.max(registeredUnits - availableUnits, 0),
    registeredUnits,
  };
}

export function latestIncidents(incidents = [], limit = 4) {
  return incidents
    .filter(isActive)
    .sort((a, b) => String(b.created_at || "").localeCompare(String(a.created_at || "")))
    .slice(0, limit);
}

export const hasCoordinates = (record) =>
  Number.isFinite(Number(record.latitude)) &&
  Number.isFinite(Number(record.longitude)) &&
  record.latitude !== null &&
  record.longitude !== null;

export const formatNumber = (value) => (Number.isFinite(value) ? value.toLocaleString("en-IN") : "—");
