import { Workflow } from "lucide-react";
import Panel from "./Panel.jsx";

const STAGES = [
  ["Query Classification", "Type and priority"],
  ["Query Decomposition", "Sub-queries and rewrite"],
  ["Hybrid Retrieval", "FAISS + BM25"],
  ["Reranking", "Cross-encoder"],
  ["CRAG / Self-RAG", "Coverage and relevance checks"],
  ["Answer + Citations", "Grounded, with sources"],
];

export default function RagPipeline() {
  return (
    <Panel title="Advanced RAG Pipeline" icon={Workflow}>
      <ol className="pipeline">
        {STAGES.map(([name, detail], index) => (
          <li key={name}>
            <span className="num">{index + 1}</span>
            <strong>{name}</strong>
            <small>{detail}</small>
          </li>
        ))}
      </ol>
    </Panel>
  );
}
