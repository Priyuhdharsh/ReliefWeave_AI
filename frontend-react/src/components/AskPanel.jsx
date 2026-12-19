import { useRef, useState } from "react";
import { Paperclip, Send, ShieldCheck, Sparkles, X } from "lucide-react";
import Panel from "./Panel.jsx";
import { api } from "../api/client.js";
import { MAX_FILES } from "../hooks/useAssistant.js";
import { extractSources } from "../lib/agents.js";

const TABS = {
  General: ["Which areas are most affected and what resources should be deployed?", "Summarise the current emergency situation in Chennai."],
  Resources: ["What food, water and medical supplies are available for affected families?", "Which resources are running low?"],
  Hospitals: ["Which hospitals have available beds and medical support?", "Where should injured people be taken?"],
  Impact: ["Assess the flood impact and identify affected people.", "Which incidents are most severe and why?"],
};
const ACCEPT = ".jpg,.jpeg,.png,.webp,.mp4,.mov,.webm,.pdf,.docx,.txt";

// Human approval: the system recommends and never dispatches; the coordinator decides.
function ReviewBar({ goal }) {
  const [state, setState] = useState({ decision: null, error: null, busy: false });
  async function decide(decision) {
    setState({ decision: null, error: null, busy: true });
    try {
      await api.reviewRecommendation(goal || "AI recommendation", decision);
      setState({ decision, error: null, busy: false });
    } catch (error) {
      setState({ decision: null, error: error.message, busy: false });
    }
  }
  if (state.decision) {
    return <div className="review-bar"><span className={`badge ${state.decision === "approved" ? "badge-ok" : "badge-warn"}`}>You {state.decision} this recommendation</span></div>;
  }
  return (
    <div className="review-bar">
      <span className="foot">Review this recommendation. Nothing is dispatched automatically.</span>
      <button className="mini-btn" disabled={state.busy} onClick={() => decide("approved")}>Approve</button>
      <button className="mini-btn reject" disabled={state.busy} onClick={() => decide("rejected")}>Reject</button>
      {state.error && <span className="bad-text" role="alert">{state.error}</span>}
    </div>
  );
}

function AssistantMessage({ result, canReview }) {
  const [full, setFull] = useState(false);
  const sources = extractSources(result);
  return (
    <div className="msg msg-ai">
      <div className="avatar" aria-hidden="true"><ShieldCheck size={16} /></div>
      <div className="msg-body">
        <div className="answer">{result.analysis || result.final_response || "No answer was returned."}</div>
        <div className="badges">
          <span className="badge">Goal: {String(result.goal_status || "unknown").replaceAll("_", " ")}</span>
          <span className={`badge ${result.validation_status === "supported" ? "badge-ok" : "badge-warn"}`}>
            Validation: {String(result.validation_status || "unknown").replaceAll("_", " ")}
          </span>
        </div>
        {sources.length > 0 && (
          <div className="sources">
            <span>Sources:</span>
            {sources.map((name) => <span className="chip" key={name}>{name}</span>)}
          </div>
        )}
        {result.media_evidence?.length > 0 && (
          <div className="note">AI-extracted from uploaded files; unverified. Check the originals before acting.</div>
        )}
        {result.final_response && (
          <button className="link-btn" onClick={() => setFull((v) => !v)}>
            {full ? "Hide full report" : "Show full report"}
          </button>
        )}
        {full && <pre className="report">{result.final_response}</pre>}
        {canReview && <ReviewBar goal={result.goal} />}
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
            <AssistantMessage key={index} result={message.result} canReview={canUse} />
          ),
        )}
        {running && <div className="thinking" role="status">Coordinating… this can take a minute.</div>}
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
