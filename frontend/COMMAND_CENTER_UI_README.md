# ReliefWeave AI — Command Center UI update

This update replaces the Streamlit dashboard presentation while preserving the existing FastAPI client, login flow, backend role checks, operational CRUD modules, and Agentic RAG request contract.

## Files changed
- `frontend/app.py` — shared dark command-centre theme; existing auth and role-based navigation retained.
- `frontend/components/dashboard.py` — reference-aligned dashboard with API-backed KPI cards, AI coordination panel, interactive Chennai map, agent/RAG/MCP/evaluation panels, and latest incident list.
- `requirements.txt` — adds Streamlit and Folium frontend dependencies.

## Install and run
From the project root, activate the existing virtual environment, then:

```powershell
pip install -r requirements.txt
$env:RW_API_BASE_URL = "http://127.0.0.1:8000"
streamlit run frontend/app.py
```

Run the FastAPI backend separately using the project's existing command.

## Data integrity notes
- Operational KPIs and incident/shelter/resource markers are read from the existing authenticated API.
- The current API stores incident/shelter/resource locations as text, not coordinates. The map therefore uses approximate Chennai locality centroids only when a known locality name is present. These markers are labelled approximate.
- Hospital records currently have no location field, so hospitals are not plotted.
- Weather, agent telemetry, MCP health, and RAGAS result endpoints are not present in the inspected API. The UI shows explicit not-connected/unavailable states and does not invent live status or evaluation scores.
- The map is an interactive OpenStreetMap-based map with selectable operational layers. It is not a live flood forecast or flood-risk feed.

## Validation performed
- Python syntax compilation passed for all frontend Python modules.
- The current execution environment did not have Streamlit installed, so a full browser render and authenticated end-to-end test still needs to be run in the project's virtual environment.
