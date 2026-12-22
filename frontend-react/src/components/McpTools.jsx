import { Plug } from "lucide-react";
import Panel from "./Panel.jsx";

function Row({ name, detail, status, tone }) {
  return (
    <li className="tool">
      <div><div className="tool-name">{name}</div><div className="tool-detail">{detail}</div></div>
      <span className={`status-pill ${tone}`}>{status}</span>
    </li>
  );
}

export default function McpTools({ weather }) {
  const weatherStatus =
    weather.status === "ok" ? ["Connected", "ok"] : weather.status === "loading" ? ["Checking…", ""] : ["Unavailable", "bad"];
  return (
    <Panel title="MCP Tools & Data" icon={Plug}>
      <ul className="tools">
        <Row name="Knowledge search" detail="search_emergency_knowledge (hybrid + rerank)" status="Health not exposed" tone="" />
        <Row name="Emergency prompts" detail="Response and evidence-analysis prompts" status="Health not exposed" tone="" />
        <Row name="Weather" detail="Open-Meteo, Chennai" status={weatherStatus[0]} tone={weatherStatus[1]} />
      </ul>
    </Panel>
  );
}
