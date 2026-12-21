import { useOutletContext } from "react-router-dom";
import AskPanel from "../components/AskPanel.jsx";
import AgentExecution from "../components/AgentExecution.jsx";
import ImpactMap from "../components/ImpactMap.jsx";
import { weatherRequested } from "../lib/weather.js";
import { useForecast } from "../hooks/useForecast.js";
import { useAuth } from "../auth/AuthContext.jsx";

export default function AIAssistant() {
  const { user } = useAuth();
  const data = useOutletContext();

  const { assistant } = data;
  const wantsWeather = weatherRequested(assistant.lastResult);
  const forecast = useForecast(wantsWeather);
  return (
    <section className="page">
      <h2 className="page-title">AI Assistant</h2>
      <p className="foot">Describe a goal, optionally attach photos, videos or documents. Every query runs through all agents (plan, research, analyse, validate) and returns a short answer, with links to the details.</p>
      <div className="two-col">
        <AskPanel assistant={assistant} canUse={user.role === "Coordinator"} />
        <AgentExecution result={assistant.lastResult} running={assistant.running} />
      </div>
      <ImpactMap incidents={data.incidents} shelters={data.shelters} hospitals={data.hospitals} resources={data.resources} agentResult={assistant.lastResult} weather={wantsWeather ? forecast : null} />
    </section>
  );
}
