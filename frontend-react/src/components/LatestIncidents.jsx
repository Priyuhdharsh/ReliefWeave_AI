import { Siren } from "lucide-react";
import Panel from "./Panel.jsx";
import { RISK_LABEL, latestIncidents, riskLevel } from "../lib/metrics.js";
import { Link } from "react-router-dom";

export default function LatestIncidents({ incidents, canAsk, onPlan }) {
  const items = latestIncidents(incidents);
  return (
    <Panel title="Latest Incidents" icon={Siren} action={<Link className="link-btn" to="/incidents">View all</Link>}>
      {items.length === 0 ? (
        <p className="foot">No active incidents in the connected records.</p>
      ) : (
        <ul className="incidents">
          {items.map((incident) => {
            const risk = riskLevel(incident.severity);
            return (
              <li key={incident.incident_id} className="incident">
                <span className={`risk risk-${risk}`}>{RISK_LABEL[risk]}</span>
                <div className="incident-text">
                  <div className="incident-title">{incident.title}</div>
                  <div className="incident-loc">{incident.location}</div>
                </div>
                {canAsk && (
                  <button className="mini-btn" onClick={() => onPlan(`Create a response plan for the incident "${incident.title}" at ${incident.location}.`)}>
                    Ask AI for plan
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </Panel>
  );
}
