import { useOutletContext } from "react-router-dom";
import AgentExecution from "../components/AgentExecution.jsx";
import Panel from "../components/Panel.jsx";

const label = (value) => String(value ?? "—").replaceAll("_", " ");

export default function AgentMonitor() {
  const { assistant } = useOutletContext();
  const result = assistant.lastResult;
  const tasks = [...(result?.research_results || []), ...(result?.blocked_results || [])];
  return (
    <section className="page">
      <h2 className="page-title">Agent Monitor</h2>
      <p className="foot">Outcome of the latest Supervisor → Research → Analysis → Validation run from this session. Run a goal in the AI Assistant to populate it.</p>
      <div className="two-col">
        <AgentExecution result={result} running={assistant.running} />
        <Panel title="Run summary">
          {!result ? <p className="foot">No run yet in this session.</p> : (
            <dl className="kv">
              <dt>Goal</dt><dd>{result.goal}</dd>
              <dt>Goal status</dt><dd>{label(result.goal_status)}</dd>
              <dt>Validation</dt><dd>{label(result.validation_status)}</dd>
              <dt>Reason</dt><dd>{result.validation_reason || "—"}</dd>
              <dt>Uploaded files</dt><dd>{result.media_evidence?.length || 0}</dd>
              <dt>Graph facts used</dt><dd>{result.graph_context ? "Yes" : "None matched"}</dd>
            </dl>
          )}
        </Panel>
      </div>
      <Panel title="Tasks planned by the Supervisor">
        {!tasks.length ? <p className="foot">No tasks to show.</p> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Task</th><th>Status</th><th>Evidence</th><th>Acceptance</th></tr></thead>
              <tbody>
                {tasks.map((t, i) => (
                  <tr key={`${t.task_id}-${i}`}>
                    <td>{t.task_id}</td><td>{t.task}</td><td>{label(t.status)}</td>
                    <td>{label(t.evidence_status)}</td><td>{label(t.acceptance_status)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </section>
  );
}
