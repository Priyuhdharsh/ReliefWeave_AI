"""ReliefWeave AI command-centre dashboard. Operational values come from the API."""
from datetime import datetime
import streamlit as st
from frontend import api_client as api
from frontend.api_client import APIError
from frontend.components.weather_service import get_chennai_weather


def _metric(label, value, note, icon, accent):
    st.markdown(f"""<div class="rw-metric" style="--accent:{accent}">
      <div class="rw-metric-top"><span>{icon} &nbsp;{label}</span><i></i></div>
      <div class="rw-metric-value">{value}</div><div class="rw-metric-note">{note}</div></div>""", unsafe_allow_html=True)


def _weather_metric(label, value, unit, icon):
    """Compact responsive weather tile; avoids Streamlit metric-value clipping."""
    st.markdown(f"""<div class='rw-weather-metric'>
      <div class='rw-weather-label'>{icon} {label}</div>
      <div class='rw-weather-value'>{value}<span>{unit}</span></div>
    </div>""", unsafe_allow_html=True)


def _panel_title(icon, title, trailing=""):
    st.markdown(f"<div class='rw-panel-title'><span>{icon} &nbsp;{title}</span><small>{trailing}</small></div>", unsafe_allow_html=True)


def render_dashboard(username="Coordinator", role="Coordinator"):
    try:
        summary = api.get('/hospitals/summary') or {}
        incidents = api.get('/incidents') or []
        resources = api.get('/resources') or []
        hospitals = api.get('/hospitals') or []
        shelters = api.get('/shelters') or []
    except APIError as error:
        st.error(f"Could not load command-centre data ({error.status_code}): {error.message}")
        return

    try:
        weather = get_chennai_weather()
        weather_error = None
    except RuntimeError as error:
        weather = None
        weather_error = str(error)

    active = [x for x in incidents if str(x.get('status', '')).upper() not in ('RESOLVED', 'CLOSED')]
    affected = sum(int(x.get('affected_people') or 0) for x in incidents)
    beds = int(summary.get('available_beds') or 0)
    shelter_open = [x for x in shelters if str(x.get('status', 'OPEN')).upper() == 'OPEN']
    resources_available = sum(int(x.get('available_quantity') or 0) for x in resources)
    resources_total = sum(int(x.get('quantity') or 0) for x in resources)

    st.markdown("""<div class="rw-command-head"><div><div class="rw-eyebrow">EMERGENCY OPERATIONS / CHENNAI REGION</div>
      <div class="rw-command-title">Flood Response Command Center</div><div class="rw-subtitle">Real-time incident intelligence, resource allocation and AI-assisted coordination.</div></div>
      <div class="rw-head-right"><span class="rw-alert-pill"><b></b> ACTIVE DISASTER · FLOOD</span><span class="rw-head-date">""" + datetime.now().strftime('%d %b %Y · %I:%M %p') + f"</span><span class='rw-user-pill'>◉ {username} · {role}</span></div></div>", unsafe_allow_html=True)

    st.markdown("<div class='rw-section-heading'>Situation overview <span>LIVE OPERATIONAL RECORDS</span></div>", unsafe_allow_html=True)
    cols = st.columns(6, gap="small")
    metrics = [
        ("Active incidents", f"{len(active):,}", f"{len(incidents)} total registered", "🚨", "#ff6688"),
        ("People affected", f"{affected:,}", "From incident records", "👥", "#37d6ae"),
        ("Available beds", f"{beds:,}", f"Across {summary.get('total_hospitals', len(hospitals))} hospitals", "🏥", "#51b9ef"),
        ("Active shelters", f"{len(shelter_open):,}", f"{len(shelters)} total registered", "🏠", "#b28aff"),
        ("Resources available", f"{resources_available:,}", f"Of {resources_total:,} registered units", "📦", "#f5b85e"),
        ("Weather intelligence", f"{weather['temperature_c']:.1f}°C" if weather else "Offline", f"{weather['condition']} · Rain {weather['precipitation_mm']:.1f} mm" if weather else "Live feed unavailable", "🌧️", "#7c91b8"),
    ]
    for col, item in zip(cols, metrics):
        with col: _metric(*item)

    st.markdown("<div class='rw-section-heading'>Command workspace <span>COORDINATION & SITUATIONAL AWARENESS</span></div>", unsafe_allow_html=True)
    left, right = st.columns([1.18, 1], gap="medium")
    with left:
        with st.container(border=True):
            _panel_title("✦", "AI emergency assistant", "COORDINATION WORKFLOW")
            st.markdown("<div class='rw-assistant-copy'>Describe an emergency objective and let ReliefWeave analyse the request, retrieve relevant knowledge and return a validated response.</div>", unsafe_allow_html=True)
            can_attach = role == "Coordinator"
            with st.form("dashboard_quick_ai", clear_on_submit=True):
                prompt = st.text_area("Emergency objective", placeholder="e.g. Assess flood reports in North Chennai and identify available shelter and medical support…", height=88, label_visibility="collapsed")
                files = st.file_uploader("Attach photos, short videos or documents (optional, up to 5)", type=["jpg", "jpeg", "png", "webp", "mp4", "mov", "webm", "pdf", "docx", "txt"], accept_multiple_files=True) if can_attach else []
                ask = st.form_submit_button("✦  Open AI coordination", use_container_width=True, type="primary")
            if ask:
                if len(prompt.strip()) < 10: st.warning("Please enter a more detailed emergency objective.")
                elif len(files or []) > 5: st.warning("Attach at most 5 files per request.")
                else:
                    attachment_ids, upload_failed = [], False
                    for file in files or []:
                        try:
                            attachment_ids.append(api.post_file("/attachments", file.name, file.getvalue())["attachment_id"])
                        except APIError as error:
                            st.error(f"{file.name} could not be uploaded: {error.message}")
                            upload_failed = True
                            break
                    if not upload_failed:
                        st.session_state.ai_pending_attachment_ids = attachment_ids
                        st.session_state.ai_pending_message = prompt.strip()
                        # app.main() applies this before creating the keyed sidebar radio.
                        # Never mutate navigation_radio_* after its widget is instantiated.
                        st.session_state.pending_navigation = "AI Assistant"
                        st.rerun()
            st.markdown("<div class='rw-inline-stats'><span>● Authenticated API</span><span>● Agentic workflow endpoint</span><span>◌ Live agent trace unavailable</span></div>", unsafe_allow_html=True)
        with st.container(border=True):
            _panel_title("◈", "Latest incidents", f"{len(active)} OPEN / ACTIVE")
            if active:
                for incident in sorted(active, key=lambda x: str(x.get('severity', '')).upper() == 'CRITICAL', reverse=True)[:4]:
                    severity = str(incident.get('severity', 'UNKNOWN')).upper()
                    css = 'critical' if severity in ('CRITICAL', 'HIGH') else 'moderate'
                    st.markdown(f"<div class='rw-incident-row'><div><b>{incident.get('title','Untitled incident')}</b><small>⌖ {incident.get('location','Location not specified')} · {int(incident.get('affected_people') or 0):,} people affected</small></div><span class='rw-severity {css}'>{severity}</span></div>", unsafe_allow_html=True)
            else:
                st.markdown("<div class='rw-empty-state'>✓ No active incidents in connected operational records.</div>", unsafe_allow_html=True)
    with right:
        with st.container(border=True):
            _panel_title("⌖", "Chennai incident map", "INTERACTIVE MAP · MILESTONE 2")
            from frontend.components.incident_map import render_chennai_map
            from frontend.components.flood_risk import load_flood_zones

            flood_zones, flood_zone_status = load_flood_zones()
            render_chennai_map(
                incidents=incidents,
                resources=resources,
                hospitals=hospitals,
                shelters=shelters,
                weather=weather,
                flood_zones=flood_zones,
                height=410,
            )
            st.markdown("""<style>
            .rw-metric-value{font-size:clamp(.92rem,1.25vw,1.28rem)!important;line-height:1.2;white-space:normal;overflow-wrap:anywhere}
            .rw-weather-metric{min-width:0;min-height:82px;padding:11px 9px;border:1px solid #2b3a56;border-radius:13px;background:linear-gradient(145deg,#17233b,#111a2d);}
            .rw-weather-label{font-size:clamp(.62rem,.75vw,.76rem);color:#a9b8d2;font-weight:650;line-height:1.3;min-height:25px;overflow-wrap:anywhere}
            .rw-weather-value{font-size:clamp(1rem,1.35vw,1.42rem);font-weight:800;line-height:1.25;color:#f5f7ff;margin-top:7px;white-space:normal;overflow-wrap:anywhere;}
            .rw-weather-value span{font-size:.68em;color:#a9b8d2;font-weight:650;margin-left:2px;}
            </style>""", unsafe_allow_html=True)
            st.markdown("<div style='font-weight:750;margin:12px 0 7px;color:#dbe7ff'>Live Chennai weather</div>", unsafe_allow_html=True)
            if weather:
                wx1, wx2, wx3, wx4 = st.columns(4, gap="small")
                with wx1: _weather_metric("Temperature", f"{weather['temperature_c']:.1f}", "°C", "🌡️")
                with wx2: _weather_metric("Humidity", str(weather['humidity_pct']), "%", "💧")
                with wx3: _weather_metric("Rainfall", f"{weather['precipitation_mm']:.1f}", "mm", "🌧️")
                with wx4: _weather_metric("Wind", f"{weather['wind_kmh']:.1f}", "km/h", "💨")
                st.caption(f"{weather['condition']} · Source: {weather['source']} · Observed: {weather['observed_at']} ({weather['timezone']}) · Fetched: {weather['fetched_at']}")
                st.info("Flood risk: Not assessed from current weather alone. A verified flood-zone dataset and additional hydrological evidence are required.")
            else:
                st.warning(weather_error or "Live weather is unavailable.")
            st.caption(f"Flood-zone intelligence: {flood_zone_status}")
        with st.container(border=True):
            _panel_title("◉", "Agent execution", "WORKFLOW COMPONENTS")
            agent_items = [("Supervisor / planner", "Goal analysis and task planning"), ("Retrieval agent", "Knowledge retrieval and evidence"), ("Response validator", "Grounding and response checks")]
            for name, desc in agent_items:
                st.markdown(f"<div class='rw-agent-line'><span class='rw-agent-icon'>✧</span><div><b>{name}</b><small>{desc}</small></div><span class='rw-not-connected'>TRACE OFF</span></div>", unsafe_allow_html=True)

    st.markdown("<div class='rw-section-heading'>Intelligence systems <span>IMPLEMENTATION VISIBILITY</span></div>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3, gap="medium")
    with c1, st.container(border=True):
        _panel_title("⟡", "RAG pipeline", "6 STAGES")
        stages = ["Query understanding", "Query decomposition", "Hybrid retrieval · BM25 + FAISS", "Reranking & context distillation", "Evidence & citation generation", "Response validation"]
        for i, stage in enumerate(stages, 1): st.markdown(f"<div class='rw-stage'><b>{i:02}</b><span>{stage}</span><i>Configured component</i></div>", unsafe_allow_html=True)
    with c2, st.container(border=True):
        _panel_title("⌘", "MCP tool gateway", "CONNECTION HEALTH")
        st.markdown("<div class='rw-system-summary'>MCP implementation is present in the project. Live server health and tool-call telemetry are not currently exposed by the API.</div>", unsafe_allow_html=True)
        for tool in ["Knowledge search", "Resource lookup", "Hospital lookup"]: st.markdown(f"<div class='rw-tool-row'><span>◇ &nbsp;{tool}</span><b>NOT VERIFIED</b></div>", unsafe_allow_html=True)
    with c3, st.container(border=True):
        _panel_title("◎", "RAGAS evaluation", "QUALITY METRICS")
        st.markdown("<div class='rw-system-summary'>Evaluation screens are ready for connected evaluation runs. No live RAGAS score endpoint is available yet.</div>", unsafe_allow_html=True)
        for metric in ["Faithfulness", "Answer relevancy", "Context precision", "Context recall"]: st.markdown(f"<div class='rw-eval-row'><span>{metric}</span><b>—</b></div>", unsafe_allow_html=True)

    st.caption("Operational metrics above are calculated from authenticated API records. Weather is fetched live from Open-Meteo and is displayed separately from incident records. Flood risk is not inferred from weather alone. Geospatial risk layers, agent traces, MCP health and RAGAS scores are not fabricated; integrations are explicitly marked unavailable until connected.")
