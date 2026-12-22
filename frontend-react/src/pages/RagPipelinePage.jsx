import { Link } from "react-router-dom";
import RagPipeline from "../components/RagPipeline.jsx";
import RagasPanel from "../components/RagasPanel.jsx";
import Panel from "../components/Panel.jsx";
import { useAuth } from "../auth/AuthContext.jsx";
import { useRagas } from "../hooks/useRagas.js";

const LAYERS = [
  ["Knowledge documents", "Food, medical, shelter, water and volunteer guidance, chunked and indexed with FAISS and BM25.", null],
  ["Graph RAG", "Follows links between incidents, hospitals, shelters and resources.", "/knowledge-graph"],
  ["Multimodal RAG", "Searches images, video moments and documents you have indexed.", "/evidence-search"],
];

export default function RagPipelinePage() {
  const { user } = useAuth();
  const isCoordinator = user.role === "Coordinator";
  const ragas = useRagas(isCoordinator);
  return (
    <section className="page">
      <h2 className="page-title">RAG Pipeline</h2>
      <p className="foot">How a question becomes a grounded answer, and the three sources the agents draw on.</p>
      <div className="two-col">
        <RagPipeline />
        <Panel title="Retrieval sources">
          <ul className="plain">
            {LAYERS.map(([name, text, to]) => (
              <li key={name}><strong>{name}</strong><div className="foot">{text} {to && <Link to={to}>Open</Link>}</div></li>
            ))}
          </ul>
        </Panel>
      </div>
      <RagasPanel ragas={ragas} canView={isCoordinator} canRun={isCoordinator} />
    </section>
  );
}
