import { AlertTriangle, Check, Circle, Loader2 } from "lucide-react";
import { Activity } from "lucide-react";
import Panel from "./Panel.jsx";
import { deriveAgentSteps } from "../lib/agents.js";

const STATE_ICON = {
  done: <Check size={14} aria-label="Done" />,
  warn: <AlertTriangle size={14} aria-label="Needs attention" />,
  running: <Loader2 size={14} className="spin" aria-label="Running" />,
  pending: <Circle size={12} aria-label="Pending" />,
};

export default function AgentExecution({ result, running }) {
  const steps = deriveAgentSteps(result, running);
  return (
    <Panel title="Agent Execution (LangGraph)" icon={Activity} className="agents"
      action={<span className={`status-pill ${running ? "run" : ""}`}>{running ? "Running" : result ? "Last run" : "Idle"}</span>}>
      <ol className="steps">
        {steps.map((step) => (
          <li key={step.key} className={`step step-${step.state}`}>
            <span className="step-icon">{STATE_ICON[step.state]}</span>
            <div className="step-text">
              <div className="step-name">{step.label}</div>
              <div className="step-detail">{step.detail}</div>
            </div>
            <span className="step-note">{step.note}</span>
          </li>
        ))}
      </ol>
      <p className="foot">Live per-agent tracing is not exposed by the API. This shows the outcome of the last run.</p>
    </Panel>
  );
}
