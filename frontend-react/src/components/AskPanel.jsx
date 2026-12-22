import { useRef, useState } from "react";
import { Paperclip, Send, ShieldCheck, Sparkles, X } from "lucide-react";
import Panel from "./Panel.jsx";
import { Link } from "react-router-dom";
import { MAX_FILES } from "../hooks/useAssistant.js";
import { deriveAgentSteps, extractSources } from "../lib/agents.js";
import { parseAnalysis } from "../lib/markdown.js";

const TABS = {
  General: ["Which areas are most affected and what resources should be deployed?", "Summarise the current emergency situation in Chennai."],
  Resources: ["What food, water and medical supplies are available for affected families?", "Which resources are running low?"],
  Hospitals: ["Which hospitals have available beds and medical support?", "Where should injured people be taken?"],
  Impact: ["Assess the flood impact and identify affected people.", "Which incidents are most severe and why?"],
};
const ACCEPT = ".jpg,.jpeg,.png,.webp,.mp4,.mov,.webm,.pdf,.docx,.txt";

// Keep the first sentences of the answer so the reply stays short; the rest is behind "Full report".
export function shorten(text, max = 280) {
  const clean = String(text || "").replace(/\s+/g, " ").trim();
  if (clean.length <= max) return clean;
  const cut = clean.slice(0, max);
  const end = Math.max(cut.lastIndexOf(". "), cut.lastIndexOf("! "), cut.lastIndexOf("? "));
  return (end > 80 ? cut.slice(0, end + 1) : cut.replace(/\s+\S*$/, "")) + (end > 80 ? "" : "…");
}

const DETAIL_LINKS = [
  ["/agent-monitor", "Agent trace"],
  ["/evidence-search", "Evidence"],
  ["/knowledge-graph", "Graph"],
  ["/reports", "Reports"],
];

const MAX_TABLE_ROWS = 6;

function DataTable({ head, rows, caption, tone }) {
  return (
    <div className="table-wrap">
      <table className="data-table">
        <caption>{caption}</caption>
        <thead><tr>{head.map((h, i) => <th key={i} scope="col">{h}</th>)}</tr></thead>
        <tbody>
          {rows.map((row, r) => (
            <tr key={r} className={tone ? tone(row) : undefined}>{row.map((cell, c) => <td key={c}>{cell}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const stateTone = (row) => (row[1] === "OK" ? "row-ok" : "row-warn");

function validationLabel(status) {
  const labels = {
    supported: "Supported by retrieved evidence",
    partially_supported: "Partially supported — review required",
    not_found: "Not verified — evidence not found",
    unsupported: "Unsupported by retrieved evidence",
    pending: "Validation pending",
  };
  return labels[status] || "Validation status unavailable";
}

function AssistantMessage({ result }) {
  const [full, setFull] = useState(false);
  const sources = extractSources(result);
  const steps = deriveAgentSteps(result, false);
  const answer = result.analysis || result.final_response || "No answer was returned.";
  const { tables, prose } = parseAnalysis(answer);
  const summary = shorten(prose || answer, 240);
  const main = tables[0];
  const hidden = main ? Math.max(0, main.rows.length - MAX_TABLE_ROWS) : 0;
  const tasks = [...(result.research_results || []), ...(result.blocked_results || [])];
  const problems = tasks.filter((t) => t.status !== "completed" || t.evidence_status === "not_found" || t.evidence_status === "partially_supported");
  return (
    <div className="msg msg-ai">
      <div className="avatar" aria-hidden="true"><ShieldCheck size={16} /></div>
      <div className="msg-body">
        <div className="answer">{summary}</div>
        <section className={`validation-banner ${result.validation_status === "supported" ? "validation-ok" : "validation-warning"}`} role="status" aria-label="Overall answer validation">
          <strong>Overall answer validation: {validationLabel(result.validation_status)}</strong>
          {result.validation_reason && <p>{result.validation_reason}</p>}
          {result.validation_status !== "supported" && (
            <p><strong>Before acting:</strong> Treat recommendations as provisional and confirm critical details with the responsible response team.</p>
          )}
          <small>Task completion and individual task evidence are separate from validation of the consolidated answer.</small>
        </section>
        {main && (
          <>
            <DataTable head={main.head} rows={main.rows.slice(0, MAX_TABLE_ROWS)} caption="Priority actions" />
            {hidden > 0 && <div className="foot">+{hidden} more row(s) in the full report.</div>}
          </>
        )}
        <DataTable
          caption="Agent status"
          head={["Agent", "Status", "Result"]}
          rows={steps.map((s) => [s.label.replace(" Agents", "").replace(" Agent", ""), s.state === "done" ? "OK" : "Check", s.note])}
          tone={stateTone}
        />
        {problems.length > 0 && (
          <DataTable
            caption="Needs attention"
            head={["Task", "State", "Why"]}
            rows={problems.map((t) => [`${t.task_id}: ${shorten(t.task, 60)}`, t.status === "blocked" ? "Blocked" : t.status === "failed" ? "Failed" : "Weak evidence", shorten(t.result, 140)])}
            tone={() => "row-warn"}
          />
        )}
        {sources.length > 0 && (
          <div className="sources">
            <span>Sources:</span>
            {sources.slice(0, 3).map((name) => <span className="chip" key={name}>{name}</span>)}
            {sources.length > 3 && <span className="chip">+{sources.length - 3} more</span>}
          </div>
        )}
        {result.media_evidence?.some((m) => m.media_type !== "weather") && (
          <div className="note">AI-extracted from uploaded files; unverified. Check the originals before acting.</div>
        )}
        <div className="detail-links">
          <span>More details:</span>
          {result.final_response && (
            <button className="link-btn" onClick={() => setFull((v) => !v)}>{full ? "Hide full report" : "Full report"}</button>
          )}
          {DETAIL_LINKS.map(([to, label]) => <Link key={to} className="link-btn" to={to}>{label}</Link>)}
        </div>
        {full && (
          <>
            {tables.slice(1).map((t, i) => <DataTable key={i} head={t.head} rows={t.rows} caption={`Table ${i + 2}`} />)}
            {main && hidden > 0 && <DataTable head={main.head} rows={main.rows.slice(MAX_TABLE_ROWS)} caption="Remaining priority actions" />}
            {tasks.length > 0 && (
              <DataTable
                caption="Research tasks"
                head={["Task", "Status", "Evidence", "Acceptance"]}
                rows={tasks.map((t) => [t.task, t.status, String(t.evidence_status).replaceAll("_", " "), String(t.acceptance_status || "not assessed").replaceAll("_", " ")])}
              />
            )}
            <pre className="report">{result.final_response}</pre>
          </>
        )}
      </div>
    </div>
  );
}

export default function AskPanel({ assistant, canUse }) {
  const [tab, setTab] = useState("General");
  const [files, setFiles] = useState([]);
  const fileInput = useRef(null);
  const { messages, running, draft, setDraft, send } = assistant;

  const addFiles = (event) => {
    const picked = [...event.target.files];
    event.target.value = "";
    setFiles((current) => [...current, ...picked].slice(0, MAX_FILES));
  };

  const submit = async (event) => {
    event.preventDefault();
    if (!canUse || running) return;
    const ok = await send(draft, files);
    if (ok) {
      setDraft("");
      setFiles([]);
    }
  };

  return (
    <Panel title="Ask ReliefWeave AI" icon={Sparkles} className="ask"
      action={
        <div className="tabs" role="tablist">
          {Object.keys(TABS).map((name) => (
            <button key={name} role="tab" aria-selected={tab === name} className={tab === name ? "tab on" : "tab"} onClick={() => setTab(name)}>
              {name}
            </button>
          ))}
        </div>
      }>
      <div className="chat" aria-live="polite">
        {messages.length === 0 && (
          <div className="empty">
            <p>Ask about the situation, resources or hospitals. You can attach photos, short videos or documents.</p>
            <div className="suggestions">
              {TABS[tab].map((text) => (
                <button key={text} className="chip chip-btn" onClick={() => setDraft(text)}>{text}</button>
              ))}
            </div>
          </div>
        )}
        {messages.map((message, index) =>
          message.role === "user" ? (
            <div className="msg msg-user" key={index}>
              <div className="bubble">{message.text}</div>
              {message.files?.length > 0 && <div className="attached">📎 {message.files.join(", ")}</div>}
            </div>
          ) : message.error ? (
            <div className="msg msg-error" role="alert" key={index}>{message.text}</div>
          ) : (
            <AssistantMessage key={index} result={message.result} />
          ),
        )}
        {running && <div className="thinking" role="status">Agents are working… complex requests can take several minutes.</div>}
      </div>

      {!canUse && <div className="note">The AI assistant is available to Coordinators.</div>}
      {files.length > 0 && (
        <div className="file-chips">
          {files.map((file, index) => (
            <span className="chip" key={`${file.name}-${index}`}>
              {file.name}
              <button aria-label={`Remove ${file.name}`} onClick={() => setFiles((c) => c.filter((_, i) => i !== index))}><X size={12} /></button>
            </span>
          ))}
        </div>
      )}
      <form className="composer" onSubmit={submit}>
        <input ref={fileInput} type="file" multiple accept={ACCEPT} hidden onChange={addFiles} aria-label="Attach files" />
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="Ask a follow-up question or upload a file (PDF, image, or report)…"
          aria-label="Your question"
          disabled={!canUse || running}
        />
        <button type="button" className="icon-btn" onClick={() => fileInput.current.click()} disabled={!canUse || running} aria-label="Attach files" title="Attach files">
          <Paperclip size={17} />
        </button>
        <button type="submit" className="send-btn" disabled={!canUse || running || !draft.trim()} aria-label="Send">
          <Send size={17} />
        </button>
      </form>
    </Panel>
  );
}
