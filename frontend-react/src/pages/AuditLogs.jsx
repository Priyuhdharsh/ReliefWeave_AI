import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client.js";
import { useAuth } from "../auth/AuthContext.jsx";

export default function AuditLogs() {
  const { user } = useAuth();
  const [rows, setRows] = useState(null);
  const [error, setError] = useState(null);
  const [username, setUsername] = useState("");
  const [action, setAction] = useState("");
  const isCoordinator = user.role === "Coordinator";

  const load = useCallback(() => {
    const params = { limit: 200 };
    if (username.trim()) params.username = username.trim();
    if (action) params.action = action;
    api.audit(params).then((data) => { setRows(data); setError(null); }).catch((e) => setError(e.message));
  }, [username, action]);
  useEffect(() => { if (isCoordinator) load(); }, [isCoordinator, load]);

  if (!isCoordinator) return <section className="page"><h2 className="page-title">Audit Logs</h2><p className="foot">Available to Coordinators.</p></section>;
  return (
    <section className="page">
      <h2 className="page-title">Audit Logs</h2>
      <p className="foot">Sign-ins, every change request, and every approve or reject decision on an AI recommendation. Reads are not logged.</p>
      {error && <div className="banner" role="alert">{error}</div>}
      <div className="filters">
        <input placeholder="Filter by username" aria-label="Username" value={username} onChange={(e) => setUsername(e.target.value)} />
        <select aria-label="Action" value={action} onChange={(e) => setAction(e.target.value)}>
          <option value="">All actions</option>
          {["login", "login.failed", "request", "recommendation.approved", "recommendation.rejected"].map((a) => <option key={a} value={a}>{a}</option>)}
        </select>
        <button className="mini-btn" onClick={load}>Refresh</button>
      </div>
      {rows === null && !error && <p className="foot">Loading…</p>}
      {rows && rows.length === 0 && <p className="foot">No matching entries.</p>}
      {rows && rows.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Time</th><th>User</th><th>Action</th><th>Request</th><th>Status</th><th>Detail</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.audit_id}>
                  <td>{new Date(r.created_at).toLocaleString()}</td><td>{r.username || "—"}{r.role ? ` (${r.role})` : ""}</td>
                  <td>{r.action}</td><td>{r.method ? `${r.method} ${r.path}` : "—"}</td><td>{r.status_code ?? "—"}</td><td>{r.detail || ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
