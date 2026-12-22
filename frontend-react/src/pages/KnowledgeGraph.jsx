import { useCallback, useEffect, useState } from "react";
import { Network } from "lucide-react";
import { api } from "../api/client.js";
import { useAuth } from "../auth/AuthContext.jsx";
import GraphView from "../components/GraphView.jsx";
import Panel from "../components/Panel.jsx";

const EXAMPLES = ["What is happening in", "Where can families get food near", "Which hospitals are near incident #1?"];

export default function KnowledgeGraph() {
  const { user } = useAuth();
  const isCoordinator = user.role === "Coordinator";
  const [summary, setSummary] = useState(null);
  const [overview, setOverview] = useState(null);
  const [question, setQuestion] = useState("");
  const [hops, setHops] = useState(2);
  const [generate, setGenerate] = useState(false);
  const [result, setResult] = useState(null);
  const [node, setNode] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [s, o] = await Promise.all([api.graphSummary(), api.graphExport(60)]);
      setSummary(s);
      setOverview(o);
      setError(null);
    } catch (e) {
      setError(e.message);
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  async function ask(event) {
    event.preventDefault();
    if (question.trim().length < 3) return;
    setBusy(true);
    setNode(null);
    try {
      setResult(await api.graphQuery(question.trim(), hops, generate));
      setError(null);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function select(id) {
    try {
      setNode(await api.graphNode(id));
    } catch (e) {
      setError(e.message);
    }
  }

  async function rebuild() {
    setBusy(true);
    try {
      setSummary(await api.graphRebuild());
      setOverview(await api.graphExport(60));
      setResult(null);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const showing = result && !result.seeds.length ? null : result;
  const nodes = showing ? showing.nodes : (overview?.nodes || []);
  const edges = showing
    ? showing.facts.map((f) => ({ source: f.source, target: f.target, relation: f.relation }))
    : (overview?.edges || []);

  return (
    <section className="page">
      <h2 className="page-title">Knowledge Graph</h2>
      <p className="foot">Incidents, hospitals, shelters, resources and documents, linked by location, need and distance. Graph RAG follows these links to answer relationship questions.</p>
      {error && <div className="banner" role="alert">{error}</div>}

      {summary && (
        <div className="badges" aria-label="Graph size">
          <span className="badge">{summary.node_count} nodes</span>
          <span className="badge">{summary.edge_count} relationships</span>
          {Object.entries(summary.nodes_by_type).map(([type, count]) => <span className="badge" key={type}>{count} {type}</span>)}
          {isCoordinator && <button className="mini-btn" onClick={rebuild} disabled={busy}>Rebuild graph</button>}
        </div>
      )}

      <form className="composer" onSubmit={ask} aria-label="Ask the graph">
        <input type="text" value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={1000}
          placeholder="Ask about incidents, hospitals, shelters or resources…" aria-label="Question" />
        <select value={hops} onChange={(e) => setHops(Number(e.target.value))} aria-label="Hops">
          {[1, 2, 3].map((n) => <option key={n} value={n}>{n} hop{n > 1 ? "s" : ""}</option>)}
        </select>
        <button className="primary" type="submit" disabled={busy || question.trim().length < 3}>{busy ? "Searching…" : "Ask"}</button>
      </form>
      {isCoordinator && (
        <label className="check"><input type="checkbox" checked={generate} onChange={(e) => setGenerate(e.target.checked)} />
          Write a cited answer with the AI (uses OpenAI)</label>
      )}
      {!result && <div className="suggestions">{EXAMPLES.map((e) => <button key={e} className="chip chip-btn" onClick={() => setQuestion(e)}>{e}</button>)}</div>}

      {result && !result.seeds.length && (
        <div className="banner warn">Nothing in the graph matched that question. Use an exact location, hospital, shelter or incident name, or a need such as food, water or medical.</div>
      )}
      {showing?.answer && (
        <Panel title="Answer" icon={Network}>
          <div className="answer">{showing.answer}</div>
          <p className="foot">AI-written from the graph facts below. References like [N2] and [R3] point to them.</p>
        </Panel>
      )}

      <div className="graph-grid">
        <Panel title={showing ? "Matched subgraph" : "Graph overview"} action={showing && <button className="link-btn" onClick={() => { setResult(null); setNode(null); }}>Back to overview</button>}>
          <GraphView nodes={nodes} edges={edges} selected={node?.id} onSelect={select} />
        </Panel>
        <Panel title={node ? node.label : "Details"}>
          {node ? (
            <>
              <p className="foot">{node.summary}</p>
              <ul className="plain">
                {node.neighbors.map((n, i) => (
                  <li key={i}><button className="link-btn" onClick={() => select(n.id)}>{n.label}</button>
                    <span className="foot"> {n.direction === "out" ? "→" : "←"} {n.relation}{n.distance_km != null ? ` · ${n.distance_km} km` : ""}</span></li>
                ))}
              </ul>
            </>
          ) : <p className="foot">Click a node to see what it is connected to.</p>}
        </Panel>
      </div>

      {showing && (
        <div className="graph-grid">
          <Panel title="Entities">
            <ul className="plain">{showing.nodes.map((n) => <li key={n.ref}><strong>[{n.ref}]</strong> {n.summary}</li>)}</ul>
          </Panel>
          <Panel title="Relationships">
            {showing.facts.length ? <ul className="plain">{showing.facts.map((f) => <li key={f.ref}><strong>[{f.ref}]</strong> {f.text}</li>)}</ul>
              : <p className="foot">No relationships between the matched entities.</p>}
          </Panel>
        </div>
      )}
    </section>
  );
}
