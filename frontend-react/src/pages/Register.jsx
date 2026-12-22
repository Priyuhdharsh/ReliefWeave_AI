import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../api/client.js";
import { useAuth } from "../auth/AuthContext.jsx";
import Panel from "../components/Panel.jsx";

const label = (key) => key.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
const cell = (value) => (value === null || value === undefined || value === "" ? "—" : String(value));

const text = (name, extra = {}) => ({ name, type: "text", required: true, ...extra });
const int = (name, extra = {}) => ({ name, type: "number", step: 1, min: 0, required: true, ...extra });
const coord = (name, limit) => ({ name, type: "number", step: "any", min: -limit, max: limit });
const pick = (name, options) => ({ name, type: "select", options, required: true });

// Each register: where to write, which fields to show, and which roles may change it.
// The server enforces the same rules; these only decide which buttons to show.
const REGISTERS = {
  "/incidents": {
    noun: "incident", id: "incident_id", endpoint: "/incidents",
    create: ["Coordinator"], edit: ["Coordinator"], remove: ["Coordinator"],
    fields: [text("title", { minLength: 3 }), { ...text("description", { minLength: 5 }), type: "textarea" }, text("location", { minLength: 2 }),
      coord("latitude", 90), coord("longitude", 180), pick("severity", ["LOW", "MEDIUM", "HIGH", "CRITICAL"]),
      int("affected_people"), pick("status", ["REPORTED", "VERIFIED", "IN_PROGRESS", "RESOLVED"])],
    defaults: { severity: "MEDIUM", status: "REPORTED", affected_people: 0 },
  },
  "/resources": {
    noun: "resource", id: "resource_id", endpoint: "/resources",
    create: ["Coordinator"], edit: ["Coordinator"], remove: ["Coordinator"],
    fields: [text("resource_name", { minLength: 2 }), text("category", { minLength: 2 }), int("quantity"), int("available_quantity"),
      text("location", { minLength: 2 }), coord("latitude", 90), coord("longitude", 180), pick("status", ["AVAILABLE", "LOW", "UNAVAILABLE"])],
    defaults: { status: "AVAILABLE" },
  },
  "/hospitals": {
    noun: "hospital", id: "hospital_id", endpoint: "/hospital",
    create: ["Coordinator"], edit: ["Coordinator", "Hospital"], remove: ["Coordinator"],
    fields: [text("hospital_name"), { ...int("total_beds"), min: 1 }, int("available_beds"), coord("latitude", 90), coord("longitude", 180),
      pick("status", ["AVAILABLE", "FULL", "CLOSED"])],
    defaults: { status: "AVAILABLE" },
    createOnly: ["hospital_name", "total_beds", "available_beds", "latitude", "longitude"], // the create API has no status field
  },
  "/shelters": {
    noun: "shelter", id: "shelter_id", endpoint: "/shelters",
    create: ["Coordinator"], edit: ["Coordinator"], remove: ["Coordinator"],
    fields: [text("shelter_name", { minLength: 2 }), text("location", { minLength: 2 }), coord("latitude", 90), coord("longitude", 180),
      int("capacity"), int("occupied_count"), pick("status", ["OPEN", "FULL", "CLOSED"])],
    defaults: { status: "OPEN", occupied_count: 0 },
  },
};

function toPayload(register, values, creating) {
  const payload = {};
  for (const field of register.fields) {
    if (creating && register.createOnly && !register.createOnly.includes(field.name)) continue;
    const raw = values[field.name];
    if (field.type === "number") {
      if (raw === "" || raw === undefined || raw === null) {
        if (!creating && !field.required) payload[field.name] = null; // clear an optional value
        continue;
      }
      payload[field.name] = Number(raw);
    } else if (raw !== undefined) payload[field.name] = typeof raw === "string" ? raw.trim() : raw;
  }
  return payload;
}

function RecordForm({ register, initial, onCancel, onSaved, creating }) {
  const [values, setValues] = useState(initial);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const fields = creating && register.createOnly ? register.fields.filter((f) => register.createOnly.includes(f.name)) : register.fields;

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    try {
      const payload = toPayload(register, values, creating);
      if (creating) await api.create(register.endpoint, payload);
      else await api.update(`${register.endpoint}/${initial[register.id]}`, payload);
      onSaved(creating ? `Created ${register.noun}.` : `Saved ${register.noun}.`);
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  }

  return (
    <Panel title={creating ? `New ${register.noun}` : `Edit ${register.noun} #${initial[register.id]}`}>
      <form className="record-form" onSubmit={submit} aria-label={`${creating ? "New" : "Edit"} ${register.noun}`}>
        {fields.map((f) => (
          <label key={f.name} className={f.type === "textarea" ? "wide" : ""}>
            <span>{label(f.name)}{f.required ? " *" : ""}</span>
            {f.type === "select" ? (
              <select value={values[f.name] ?? ""} onChange={(e) => setValues({ ...values, [f.name]: e.target.value })}>
                {f.options.map((o) => <option key={o} value={o}>{o}</option>)}
              </select>
            ) : f.type === "textarea" ? (
              <textarea rows={3} required={f.required} minLength={f.minLength} value={values[f.name] ?? ""} onChange={(e) => setValues({ ...values, [f.name]: e.target.value })} />
            ) : (
              <input type={f.type} required={f.required} minLength={f.minLength} min={f.min} max={f.max} step={f.step}
                value={values[f.name] ?? ""} onChange={(e) => setValues({ ...values, [f.name]: e.target.value })} />
            )}
          </label>
        ))}
        {error && <div className="banner wide" role="alert">{error}</div>}
        <div className="wide form-actions">
          <button className="primary" type="submit" disabled={busy}>{busy ? "Saving…" : "Save"}</button>
          <button type="button" className="mini-btn" onClick={onCancel}>Cancel</button>
        </div>
      </form>
    </Panel>
  );
}

// One register (incidents, resources, hospitals or shelters): search, create, edit, delete.
export default function Register({ title, path }) {
  const { user } = useAuth();
  const register = REGISTERS[path];
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [query, setQuery] = useState("");
  const [form, setForm] = useState(null); // { creating, initial }

  const load = useCallback(() => {
    return api.list(path).then((data) => { setRows(data || []); setError(""); }).catch((e) => setError(e.message));
  }, [path]);

  useEffect(() => {
    setRows(null); setError(""); setNotice(""); setForm(null); setQuery("");
    load();
  }, [load]);

  const columns = useMemo(() => (rows?.length ? Object.keys(rows[0]) : []), [rows]);
  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return needle ? (rows || []).filter((row) => Object.values(row).some((v) => String(v).toLowerCase().includes(needle))) : rows || [];
  }, [rows, query]);

  const canCreate = register?.create.includes(user.role);
  const canEdit = register?.edit.includes(user.role);
  const canRemove = register?.remove.includes(user.role);

  async function remove(row) {
    if (!window.confirm(`Delete this ${register.noun}? This cannot be undone.`)) return;
    try {
      await api.remove(`${register.endpoint}/${row[register.id]}`);
      setNotice(`Deleted ${register.noun}.`);
      await load();
    } catch (e) {
      setError(e.message);
    }
  }

  const saved = async (message) => { setForm(null); setNotice(message); setError(""); await load(); };

  return (
    <section className="page">
      <h2 className="page-title">{title}</h2>
      {error && <div className="banner" role="alert">{error}</div>}
      {notice && <div className="banner ok" role="status">{notice}</div>}
      {form && register && <RecordForm register={register} initial={form.initial} creating={form.creating} onCancel={() => setForm(null)} onSaved={saved} />}
      {rows === null && !error && <p className="foot">Loading…</p>}
      {rows && (
        <div className="filters">
          <input className="search" placeholder={`Search ${title.toLowerCase()}…`} value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search" />
          {canCreate && <button className="primary" onClick={() => setForm({ creating: true, initial: { ...register.defaults } })}>Add {register.noun}</button>}
        </div>
      )}
      {rows && rows.length === 0 && <p className="foot">No records found.</p>}
      {rows && rows.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead><tr>{columns.map((c) => <th key={c}>{label(c)}</th>)}{(canEdit || canRemove) && <th>Actions</th>}</tr></thead>
            <tbody>
              {visible.map((row, i) => (
                <tr key={row[register?.id] ?? i}>
                  {columns.map((c) => <td key={c}>{cell(row[c])}</td>)}
                  {(canEdit || canRemove) && (
                    <td>
                      {canEdit && <button className="mini-btn" onClick={() => setForm({ creating: false, initial: { ...row } })}>Edit</button>}{" "}
                      {canRemove && <button className="link-btn bad-text" onClick={() => remove(row)}>Delete</button>}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
