import { useEffect, useMemo, useState } from "react";
import { api } from "../api/client.js";

const label = (key) => key.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
const cell = (value) => (value === null || value === undefined || value === "" ? "—" : String(value));

// Read-only table for one register (incidents, resources, hospitals or shelters).
export default function Register({ title, path }) {
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");

  useEffect(() => {
    let cancelled = false;
    setRows(null);
    setError("");
    api.list(path).then((data) => !cancelled && setRows(data || [])).catch((e) => !cancelled && setError(e.message));
    return () => { cancelled = true; };
  }, [path]);

  const columns = useMemo(() => (rows?.length ? Object.keys(rows[0]) : []), [rows]);
  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return needle ? (rows || []).filter((row) => Object.values(row).some((v) => String(v).toLowerCase().includes(needle))) : rows || [];
  }, [rows, query]);

  return (
    <section className="page">
      <h2 className="page-title">{title}</h2>
      <p className="foot">Read-only view. Create and edit records in the Streamlit app for now.</p>
      {error && <div className="banner" role="alert">{error}</div>}
      {rows === null && !error && <p className="foot">Loading…</p>}
      {rows && rows.length === 0 && <p className="foot">No records found.</p>}
      {rows && rows.length > 0 && (
        <>
          <input className="search" placeholder={`Search ${title.toLowerCase()}…`} value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search" />
          <div className="table-wrap">
            <table>
              <thead><tr>{columns.map((c) => <th key={c}>{label(c)}</th>)}</tr></thead>
              <tbody>{visible.map((row, i) => <tr key={i}>{columns.map((c) => <td key={c}>{cell(row[c])}</td>)}</tr>)}</tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
