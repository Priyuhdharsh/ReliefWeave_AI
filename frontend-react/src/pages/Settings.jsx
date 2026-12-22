import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import Panel from "../components/Panel.jsx";
import { useAuth } from "../auth/AuthContext.jsx";

export default function Settings() {
  const { user } = useAuth();
  const [perms, setPerms] = useState(null);
  const [status, setStatus] = useState(null);
  const [error, setError] = useState(null);
  const isCoordinator = user.role === "Coordinator";

  useEffect(() => {
    api.myPermissions().then(setPerms).catch((e) => setError(e.message));
    if (isCoordinator) api.systemStatus().then(setStatus).catch((e) => setError(e.message));
  }, [isCoordinator]);

  return (
    <section className="page">
      <h2 className="page-title">Settings</h2>
      {error && <div className="banner" role="alert">{error}</div>}
      <div className="two-col">
        <Panel title="Your account">
          <dl className="kv"><dt>Username</dt><dd>{user.username}</dd><dt>Role</dt><dd>{user.role}</dd></dl>
          {perms && <><p className="foot">What this role can do:</p>
            <ul className="perm-list">{perms.permissions.map((p) => <li key={p} className="badge">{p}</li>)}</ul></>}
        </Panel>
        {isCoordinator && (
          <Panel title="System configuration">
            {!status ? <p className="foot">Loading…</p> : (
              <dl className="kv">
                <dt>Language model</dt><dd>{status.llm.model} ({status.llm.provider})</dd>
                <dt>OpenAI key</dt><dd><span className={`status-pill ${status.llm.api_key_configured ? "ok" : "bad"}`}>{status.llm.api_key_configured ? "Configured" : "Missing"}</span></dd>
                <dt>Embeddings</dt><dd>{status.embedding.model} ({status.embedding.provider})</dd>
                <dt>Hybrid weights</dt><dd>{status.retrieval.semantic_weight} semantic / {status.retrieval.bm25_weight} BM25</dd>
                <dt>CRAG retries</dt><dd>{status.retrieval.crag_max_retries}</dd>
              </dl>
            )}
            <p className="foot">Read-only. Change these in config/config.yaml and .env.</p>
          </Panel>
        )}
      </div>
      {isCoordinator && status && (
        <Panel title="Stored data">
          <div className="badges">{Object.entries(status.data).map(([k, v]) => <span className="badge" key={k}>{v} {k.replaceAll("_", " ")}</span>)}</div>
        </Panel>
      )}
    </section>
  );
}
