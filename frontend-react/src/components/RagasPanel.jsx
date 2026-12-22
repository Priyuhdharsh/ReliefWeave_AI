import { BarChart3 } from "lucide-react";
import Panel from "./Panel.jsx";

export const RAGAS_METRICS = [
  ["faithfulness", "Faithfulness"],
  ["answer_relevancy", "Answer Relevancy"],
  ["context_precision", "Context Precision"],
  ["context_recall", "Context Recall"],
];

export const score = (value) => (value === null || value === undefined ? "—" : value.toFixed(2));

export default function RagasPanel({ ragas, canView, canRun }) {
  const { report, run, error, loading, start } = ragas;
  const running = run?.status === "running";

  return (
    <Panel title="RAGAS Evaluation (Answer Quality)" icon={BarChart3}
      action={canRun && (
        <button className="mini-btn" onClick={start} disabled={running}>{running ? "Running…" : "Run"}</button>
      )}>
      {!canView ? (
        <p className="foot">RAGAS scores are available to Coordinators.</p>
      ) : (
        <>
          <div className="scores">
            {RAGAS_METRICS.map(([key, label]) => (
              <div className="score" key={key}>
                <div className="score-label">{label}</div>
                <div className="score-value">{loading ? "…" : score(report?.aggregate?.[key]?.mean)}</div>
              </div>
            ))}
          </div>
          {error && <p className="foot bad-text">{error}</p>}
          {!report && !loading && !error && <p className="foot">No evaluation has been run yet.</p>}
          {run?.status === "failed" && <p className="foot bad-text">{run.error}</p>}
          {report?.references_status !== "reviewed" && report && (
            <p className="foot warn-text">Reference answers are unreviewed drafts, so precision and recall are provisional.</p>
          )}
        </>
      )}
    </Panel>
  );
}
