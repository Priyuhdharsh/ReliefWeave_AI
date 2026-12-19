# ReliefWeave AI – React command center

A React (Vite) front end for the existing FastAPI backend. It uses the same sign-in, roles and
endpoints as the Streamlit app in `../frontend`, which keeps working.

## Run it

```bash
# 1. Backend (from the project root, with the virtual environment active)
uvicorn src.api.main:app --reload            # http://127.0.0.1:8000

# 2. React app
cd frontend-react
npm install
npm run dev                                   # http://localhost:5173
```

Sign in with a backend user (see `python -m src.auth.create_user`). The Coordinator role sees everything.

In development, requests to `/api/...` are forwarded to the backend by Vite, so no CORS setup is
needed. If the backend is elsewhere: `VITE_PROXY_TARGET=http://host:8000 npm run dev`.

## Other commands

```bash
npm test         # 38 tests (Vitest + Testing Library)
npm run build    # production build in dist/
```

For production, serve `dist/` and route `/api` to the backend with a reverse proxy
(or set `VITE_API_BASE_URL` at build time and enable CORS on the backend). Use HTTPS.

## What is wired to real data

| Panel | Source |
|---|---|
| KPI cards | `/incidents`, `/hospitals/summary`, `/shelters`, `/resources` |
| Weather | Open-Meteo, called from the browser |
| Ask ReliefWeave AI | `POST /emergency/coordinate`, with `/attachments` uploads (images, video, documents) |
| Incident map | Coordinates of incidents, shelters, hospitals and resources, on OpenStreetMap tiles, darkened with CSS |
| Agent Execution | The outcome of the last assistant run (the API has no live agent trace) |
| RAGAS Evaluation | `/evaluations/ragas` (Coordinator only) |
| Latest Incidents | `/incidents`; "Ask AI for plan" fills the assistant question |

Not shown because the backend has no data for it: day-over-day changes on the KPI cards, a flood-risk
heat map, live MCP tool health, and per-agent progress while a run is in flight.

## Map tiles

The map uses the public OpenStreetMap tile server, which needs no key but is meant for light use
(see the [tile usage policy](https://operations.osmfoundation.org/policies/tiles/)). For heavy or
production traffic, switch the `TileLayer` URL in `src/components/ImpactMap.jsx` to a provider you
have an account with. CARTO's free basemaps now require an API key.

## Not built yet

Create, edit and delete forms, the Evidence page, and Agent Monitor, RAG Pipeline, Reports, MCP Tools,
Settings and Audit Logs. These show a "not built yet" page; use the Streamlit app for them.
Incidents, Resources, Hospitals and Shelters are read-only tables, and Evaluations has a full results page.
