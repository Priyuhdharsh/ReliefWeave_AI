import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import Panel from "../components/Panel.jsx";
import McpTools from "../components/McpTools.jsx";
import { useAuth } from "../auth/AuthContext.jsx";
import { useWeather } from "../hooks/useWeather.js";

export default function McpToolsPage() {
  const { user } = useAuth();
  const weather = useWeather();
  const [status, setStatus] = useState(null);
  const [error, setError] = useState(null);
  const isCoordinator = user.role === "Coordinator";
  useEffect(() => {
    if (isCoordinator) api.systemStatus().then(setStatus).catch((e) => setError(e.message));
  }, [isCoordinator]);

  if (!isCoordinator) return <section className="page"><h2 className="page-title">MCP Tools</h2><p className="foot">Available to Coordinators.</p></section>;
  return (
    <section className="page">
      <h2 className="page-title">MCP Tools</h2>
      <p className="foot">The Model Context Protocol server the Research Agents call to search the knowledge base.</p>
      {error && <div className="banner" role="alert">{error}</div>}
      <div className="two-col">
        <Panel title={status ? status.mcp.server_name : "MCP server"}>
          {!status ? <p className="foot">Loading…</p> : (
            <>
              <p className="foot">Transport: {status.mcp.transport}. Search uses {Math.round(status.retrieval.semantic_weight * 100)}% semantic and {Math.round(status.retrieval.bm25_weight * 100)}% keyword scoring, then reranks.</p>
              <ul className="plain">
                {status.mcp.catalog.map((item) => (
                  <li key={item.name}><strong>{item.name}</strong> <span className="badge">{item.kind}</span><div className="foot">{item.description}</div></li>
                ))}
              </ul>
            </>
          )}
        </Panel>
        <McpTools weather={weather} />
      </div>
    </section>
  );
}
