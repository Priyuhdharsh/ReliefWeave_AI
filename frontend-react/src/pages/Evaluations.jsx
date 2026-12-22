import { RAGAS_METRICS, score } from "../components/RagasPanel.jsx";
import { useAuth } from "../auth/AuthContext.jsx";
import { useRagas } from "../hooks/useRagas.js";

export default function Evaluations() {
  const { user } = useAuth();
  const isCoordinator = user.role === "Coordinator";
  const { report, run, error, loading, start } = useRagas(isCoordinator);
  const running = run?.status === "running";

  if (!isCoordinator) return <section className="page"><h2 className="page-title">Evaluations</h2><p className="foot">Available to Coordinators.</p></section>;

  return (
    <section className="page">
      <h2 className="page-title">RAGAS evaluation</h2>
      <p className="foot">Scores run from 0 to 1; higher is better. A run makes many OpenAI calls and can take several minutes.</p>
      <button className="primary" onClick={start} disabled={running}>{running ? "Running…" : "Run RAGAS evaluation"}</button>
      {run?.status === "running" && run.progress?.total > 0 && (
        <progress max={run.progress.total} value={run.progress.done} aria-label="Evaluation progress" />
      )}
      {error && <div className="banner" role="alert">{error}</div>}
      {run?.status === "failed" && <div className="banner" role="alert">{run.error}</div>}
      {loading && <p className="foot">Loading…</p>}
      {!loading && !report && <p className="foot">No evaluation has been run yet.</p>}
      {report && (
        <>
          <div className="scores big">
            {RAGAS_METRICS.map(([key, name]) => (
              <div className="score" key={key}>
                <div className="score-label">{name}</div>
                <div className="score-value">{score(report.aggregate?.[key]?.mean)}</div>
                <div className="foot">{report.aggregate?.[key]?.n ?? 0} of {report.total_questions} scored</div>
              </div>
            ))}
          </div>
          {report.references_status !== "reviewed" && (
            <div className="banner warn">Reference answers are unreviewed drafts. Context precision and recall are provisional.</div>
          )}
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Question</th><th>Result</th>{RAGAS_METRICS.map(([, n]) => <th key={n}>{n}</th>)}</tr></thead>
              <tbody>
                {report.results.map((r) => (
                  <tr key={r.query_id}>
                    <td>{r.query_id}</td><td>{r.question}</td>
                    <td>{r.status === "scored" ? "Scored" : `Not scored: ${r.reason}`}</td>
                    {RAGAS_METRICS.map(([key]) => <td key={key}>{score(r.scores?.[key])}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="foot">Judge model {report.evaluator_llm} · RAGAS {report.ragas_version}</p>
        </>
      )}
    </section>
  );
}
