import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api/client.js";
import { useAuth } from "../auth/AuthContext.jsx";
import Panel from "../components/Panel.jsx";

const MODALITIES = [["", "All types"], ["image", "Images"], ["video", "Videos"], ["document", "Documents"]];

function indexState(index) {
  if (!index) return { label: "Not indexed", cls: "" };
  if (index.stale) return { label: "Out of date", cls: "badge-warn" };
  return { label: `Indexed · ${index.chunks} part${index.chunks === 1 ? "" : "s"}`, cls: "badge-ok" };
}

export default function EvidenceSearch() {
  const { user } = useAuth();
  const isCoordinator = user.role === "Coordinator";
  const canUpload = user.role !== "Stakeholder";
  const [query, setQuery] = useState("");
  const [modality, setModality] = useState("");
  const [search, setSearch] = useState(null);
  const [files, setFiles] = useState([]);
  const [index, setIndex] = useState({});
  const [busyId, setBusyId] = useState(null);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const fileInput = useRef(null);

  const load = useCallback(async () => {
    try {
      const [list, status] = await Promise.all([api.attachments(), api.evidenceIndex()]);
      setFiles(list);
      setIndex(Object.fromEntries(status.map((s) => [s.attachment_id, s])));
    } catch (e) {
      setError(e.message);
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  async function run(event) {
    event.preventDefault();
    setSearching(true);
    try {
      setSearch(await api.evidenceSearch(query.trim(), modality));
      setError(null);
    } catch (e) {
      setError(e.message);
    } finally {
      setSearching(false);
    }
  }

  async function act(id, action, success) {
    setBusyId(id);
    setNotice(null);
    try {
      const result = await action();
      setNotice(success(result));
      setError(null);
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyId(null);
    }
  }

  async function upload(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setBusyId("upload");
    try {
      await api.uploadAttachment(file);
      setNotice(`Uploaded ${file.name}.`);
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyId(null);
    }
  }

  return (
    <section className="page">
      <h2 className="page-title">Evidence Search</h2>
      <p className="foot">Search images, video moments and documents together. Only files that have been indexed can be found.</p>
      {error && <div className="banner" role="alert">{error}</div>}
      {notice && <div className="banner ok" role="status">{notice}</div>}

      <form className="composer" onSubmit={run} aria-label="Search evidence">
        <input type="text" value={query} onChange={(e) => setQuery(e.target.value)} maxLength={1000}
          placeholder="e.g. stranded families on a flooded street" aria-label="Search query" />
        <select value={modality} onChange={(e) => setModality(e.target.value)} aria-label="Type">
          {MODALITIES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
        <button className="primary" type="submit" disabled={searching || query.trim().length < 3}>{searching ? "Searching…" : "Search"}</button>
      </form>

      {search && (
        <Panel title={`${search.results.length} result${search.results.length === 1 ? "" : "s"}`}>
          {!search.results.length && <p className="foot">No indexed evidence matched. Index your files below, or try different words.</p>}
          <ul className="plain results">
            {search.results.map((hit) => (
              <li key={hit.chunk_id} className="hit">
                <div className="hit-head">
                  <strong>{hit.name}</strong>
                  <span className="badge">{hit.modality}</span>
                  <span className="badge badge-ok">{hit.locator}</span>
                  <span className="foot">match {Math.round(hit.score * 100)}%</span>
                </div>
                <div className="answer">{hit.text}</div>
              </li>
            ))}
          </ul>
          <p className="foot">{search.trust}</p>
        </Panel>
      )}

      <Panel title="Uploaded evidence" action={canUpload && (
        <>
          <input ref={fileInput} type="file" hidden onChange={upload} aria-label="Upload file" />
          <button className="mini-btn" onClick={() => fileInput.current?.click()} disabled={busyId === "upload"}>
            {busyId === "upload" ? "Uploading…" : "Upload file"}
          </button>
        </>
      )}>
        {!files.length ? <p className="foot">No files uploaded yet.</p> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>File</th><th>Type</th><th>Search index</th>{isCoordinator && <th>Actions</th>}</tr></thead>
              <tbody>
                {files.map((f) => {
                  const state = indexState(index[f.attachment_id]);
                  return (
                    <tr key={f.attachment_id}>
                      <td>{f.original_name}</td>
                      <td>{f.media_type}</td>
                      <td><span className={`badge ${state.cls}`}>{state.label}</span></td>
                      {isCoordinator && (
                        <td>
                          <button className="mini-btn" disabled={busyId === f.attachment_id}
                            onClick={() => act(f.attachment_id, () => api.indexAttachment(f.attachment_id), (r) => `Indexed ${f.original_name}: ${r.chunks} searchable part(s).${r.note ? ` ${r.note}` : ""}`)}>
                            {busyId === f.attachment_id ? "Working…" : index[f.attachment_id] ? "Re-index" : "Index"}
                          </button>{" "}
                          {index[f.attachment_id] && (
                            <button className="link-btn" disabled={busyId === f.attachment_id}
                              onClick={() => act(f.attachment_id, () => api.removeIndex(f.attachment_id), () => `Removed ${f.original_name} from the search index.`)}>
                              Remove
                            </button>
                          )}
                        </td>
                      )}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
        {isCoordinator && <p className="foot">Indexing reads the file with an AI model and creates embeddings (uses OpenAI, can take a minute for videos).</p>}
      </Panel>
    </section>
  );
}
