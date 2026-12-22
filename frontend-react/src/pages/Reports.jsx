import { useOutletContext } from "react-router-dom";
import { Download, Printer } from "lucide-react";
import { computeKpis, formatNumber, isActive, latestIncidents } from "../lib/metrics.js";

const SEVERITIES = ["CRITICAL", "HIGH", "MEDIUM", "LOW"];

export function buildReport(data, now = new Date()) {
  const kpi = computeKpis(data);
  const active = data.incidents.filter(isActive);
  const bySeverity = SEVERITIES.map((s) => [s, active.filter((i) => String(i.severity).toUpperCase() === s).length]);
  const lowStock = data.resources.filter((r) => r.quantity > 0 && r.available_quantity / r.quantity <= 0.25);
  const crowded = data.shelters.filter((s) => s.capacity > 0 && s.occupied_count / s.capacity >= 0.8);
  return { generated: now.toLocaleString(), kpi, bySeverity, top: latestIncidents(data.incidents, 5), lowStock, crowded };
}

export function reportToMarkdown(r) {
  const lines = [
    `# ReliefWeave AI situation report`, `Generated: ${r.generated}`, "",
    "## Summary",
    `- Active incidents: ${r.kpi.activeIncidents} of ${r.kpi.totalIncidents}`,
    `- People affected (active incidents): ${formatNumber(r.kpi.peopleAffected)}`,
    `- Hospital beds available: ${formatNumber(r.kpi.availableBeds)} of ${formatNumber(r.kpi.totalBeds)}`,
    `- Open shelters: ${r.kpi.openShelters} of ${r.kpi.totalShelters}`,
    `- Resource units in use: ${formatNumber(r.kpi.resourcesDeployed)} of ${formatNumber(r.kpi.registeredUnits)}`,
    "", "## Active incidents by severity",
    ...r.bySeverity.map(([s, n]) => `- ${s}: ${n}`),
    "", "## Latest active incidents",
    ...(r.top.length ? r.top.map((i) => `- ${i.title} (${i.location}), ${i.severity}, ${formatNumber(i.affected_people)} affected, ${i.status}`) : ["- None"]),
    "", "## Attention needed",
    ...(r.lowStock.length ? r.lowStock.map((x) => `- Low stock: ${x.resource_name} (${x.available_quantity} of ${x.quantity}) at ${x.location}`) : ["- No resources are below 25% stock."]),
    ...(r.crowded.length ? r.crowded.map((x) => `- Shelter nearly full: ${x.shelter_name} (${x.occupied_count} of ${x.capacity})`) : ["- No shelters are above 80% occupancy."]),
  ];
  return lines.join("\n");
}

export default function Reports() {
  const data = useOutletContext();
  const report = buildReport(data);
  const download = () => {
    const url = URL.createObjectURL(new Blob([reportToMarkdown(report)], { type: "text/markdown" }));
    const link = Object.assign(document.createElement("a"), { href: url, download: "reliefweave-situation-report.md" });
    link.click();
    URL.revokeObjectURL(url);
  };
  return (
    <section className="page">
      <h2 className="page-title">Reports</h2>
      <div className="filters no-print">
        <button className="mini-btn" onClick={download}><Download size={13} /> Download</button>
        <button className="mini-btn" onClick={() => window.print()}><Printer size={13} /> Print</button>
      </div>
      <article className="report-sheet" aria-label="Situation report">
        <h3>Situation report</h3>
        <p className="foot">Generated {report.generated} from the live registers.</p>
        <dl className="kv">
          <dt>Active incidents</dt><dd>{report.kpi.activeIncidents} of {report.kpi.totalIncidents}</dd>
          <dt>People affected</dt><dd>{formatNumber(report.kpi.peopleAffected)}</dd>
          <dt>Hospital beds available</dt><dd>{formatNumber(report.kpi.availableBeds)} of {formatNumber(report.kpi.totalBeds)}</dd>
          <dt>Open shelters</dt><dd>{report.kpi.openShelters} of {report.kpi.totalShelters}</dd>
          <dt>Resource units in use</dt><dd>{formatNumber(report.kpi.resourcesDeployed)} of {formatNumber(report.kpi.registeredUnits)}</dd>
        </dl>
        <h3>Active incidents by severity</h3>
        <div className="badges">{report.bySeverity.map(([s, n]) => <span className="badge" key={s}>{s}: {n}</span>)}</div>
        <h3>Latest active incidents</h3>
        {report.top.length ? <ul className="plain">{report.top.map((i) => <li key={i.incident_id}>{i.title} ({i.location}), {i.severity}, {formatNumber(i.affected_people)} affected</li>)}</ul> : <p className="foot">None.</p>}
        <h3>Attention needed</h3>
        <ul className="plain">
          {report.lowStock.map((x) => <li key={`r${x.resource_id}`} className="warn-text">Low stock: {x.resource_name} ({x.available_quantity} of {x.quantity}) at {x.location}</li>)}
          {report.crowded.map((x) => <li key={`s${x.shelter_id}`} className="warn-text">Shelter nearly full: {x.shelter_name} ({x.occupied_count} of {x.capacity})</li>)}
          {!report.lowStock.length && !report.crowded.length && <li className="foot">Nothing needs attention.</li>}
        </ul>
      </article>
    </section>
  );
}
