import { useOutletContext } from "react-router-dom";
import { BedDouble, CloudRain, Home, Package, Siren, Users } from "lucide-react";
import KpiCard from "../components/KpiCard.jsx";
import AskPanel from "../components/AskPanel.jsx";
import ImpactMap from "../components/ImpactMap.jsx";
import AgentExecution from "../components/AgentExecution.jsx";
import RagPipeline from "../components/RagPipeline.jsx";
import RagasPanel from "../components/RagasPanel.jsx";
import McpTools from "../components/McpTools.jsx";
import LatestIncidents from "../components/LatestIncidents.jsx";
import { useAuth } from "../auth/AuthContext.jsx";
import { useRagas } from "../hooks/useRagas.js";
import { weatherRequested } from "../lib/weather.js";
import { useForecast } from "../hooks/useForecast.js";
import { useWeather } from "../hooks/useWeather.js";
import { computeKpis, formatNumber } from "../lib/metrics.js";

export default function Dashboard() {
  const { user } = useAuth();
  const isCoordinator = user.role === "Coordinator";
  const data = useOutletContext();
  const assistant = data.assistant;
  const ragas = useRagas(isCoordinator);
  const weather = useWeather();
  const wantsWeather = weatherRequested(assistant.lastResult);
  const forecast = useForecast(wantsWeather);
  const kpi = computeKpis(data);
  const failed = Object.keys(data.errors);

  return (
    <>
      {failed.length > 0 && (
        <div className="banner" role="alert">Some data could not be loaded ({failed.join(", ")}). Figures may be incomplete.</div>
      )}

      <section className="kpis" aria-label="Key figures">
        <KpiCard icon={Siren} tone="red" label="Active Incidents" value={formatNumber(kpi.activeIncidents)} note={`${kpi.totalIncidents} registered`} />
        <KpiCard icon={Users} tone="green" label="People Affected" value={formatNumber(kpi.peopleAffected)} note="In active incidents" />
        <KpiCard icon={BedDouble} tone="blue" label="Available Hospital Beds"
          value={formatNumber(kpi.availableBeds)} note={kpi.bedPercent === null ? "No hospital data" : `of ${formatNumber(kpi.totalBeds)} (${kpi.bedPercent}%)`} />
        <KpiCard icon={Home} tone="purple" label="Active Shelters" value={formatNumber(kpi.openShelters)} note={`${kpi.totalShelters} registered`} />
        <KpiCard icon={Package} tone="orange" label="Resources Deployed" value={formatNumber(kpi.resourcesDeployed)} note={`of ${formatNumber(kpi.registeredUnits)} units`} />
        <KpiCard icon={CloudRain} tone="cyan" label="Chennai"
          value={weather.weather ? `${weather.weather.temperature}°C` : "—"}
          note={weather.status === "ok" ? weather.weather.label : weather.status === "loading" ? "Loading…" : "Weather unavailable"} />
      </section>

      <div className="row-main">
        <AskPanel assistant={assistant} canUse={isCoordinator} />
        <ImpactMap incidents={data.incidents} shelters={data.shelters} hospitals={data.hospitals} resources={data.resources} agentResult={assistant.lastResult} weather={wantsWeather ? forecast : null} />
      </div>

      <div className="row-lower">
        <AgentExecution result={assistant.lastResult} running={assistant.running} />
        <div className="stack">
          <RagPipeline />
          <RagasPanel ragas={ragas} canView={isCoordinator} canRun={isCoordinator} />
        </div>
        <div className="stack">
          <McpTools weather={weather} />
          <LatestIncidents incidents={data.incidents} canAsk={isCoordinator} onPlan={assistant.setDraft} />
        </div>
      </div>
    </>
  );
}
