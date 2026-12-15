
import streamlit as st
import requests

from datetime import datetime


# =====================================================
# CONFIGURATION
# =====================================================

API_BASE_URL = "http://127.0.0.1:8000"

EMERGENCY_ENDPOINT = (
    f"{API_BASE_URL}/emergency/coordinate"
)

HOSPITAL_SUMMARY_ENDPOINT = (
    f"{API_BASE_URL}/hospitals/summary"
)


# =====================================================
# STYLES
# =====================================================

def load_styles():

    st.markdown("""
    <style>

    .stApp {
        background: #101126;
        color: #f4f1ff;
    }

    .block-container {
        padding: 0.7rem 1.2rem 1rem 1.2rem;
        max-width: 1800px;
    }

    h1, h2, h3, h4 {
        color: #f4f1ff;
    }

    .brand {
        font-size: 19px;
        font-weight: 800;
        color: white;
    }

    .small-text {
        font-size: 10px;
        color: #aaa5c8;
    }

    .disaster {
        background: #48213b;
        color: #ff9db4;
        border-radius: 7px;
        padding: 7px;
        text-align: center;
        font-size: 11px;
        font-weight: bold;
    }

    .kpi {
        background: #211e3e;
        border: 1px solid #393454;
        border-radius: 9px;
        padding: 9px;
        height: 82px;
    }

    .kpi-label {
        font-size: 10px;
        color: #c8c2e3;
    }

    .kpi-value {
        font-size: 23px;
        font-weight: 800;
        color: white;
        margin-top: 5px;
    }

    .kpi-note {
        font-size: 9px;
        color: #9691b4;
    }

    .agent-row, .stage-row, .tool-row, .incident-row {
        background: #252243;
        border: 1px solid #393456;
        border-radius: 6px;
        padding: 7px;
        margin-bottom: 5px;
        font-size: 10px;
        color: #eeeaff;
    }

    .pending {
        float: right;
        color: #fbbf24;
        font-size: 9px;
    }

    .map {
        height: 190px;
        border: 1px solid #405577;
        border-radius: 9px;
        padding: 48px 10px 10px 10px;
        text-align: center;
        color: white;
        background:
            linear-gradient(35deg, transparent 48%, #344765 49%, #344765 50%, transparent 51%),
            linear-gradient(125deg, transparent 48%, #344765 49%, #344765 50%, transparent 51%),
            #14243c;
        background-size: 48px 48px;
    }

    .map-title {
        font-size: 22px;
        font-weight: bold;
    }

    .map-warning {
        color: #fbbf24;
        font-size: 10px;
        margin-top: 14px;
    }

    div[data-testid="stTextArea"] textarea {
        background: #29263a;
        color: white;
        border: 1px solid #494363;
    }

    div.stButton > button {
        background: #7656d6;
        color: white;
        border: none;
        border-radius: 6px;
        font-size: 12px;
    }

    div.stButton > button:hover {
        background: #896be5;
        color: white;
    }

    </style>
    """, unsafe_allow_html=True)


# =====================================================
# REUSABLE UI COMPONENTS
# =====================================================

def render_kpi(icon, label, value, color, note=""):

    st.markdown(f"""
    <div class="kpi" style="border-left:4px solid {color};">
        <div class="kpi-label">{icon} {label}</div>
        <div class="kpi-value">{value}</div>
        <div class="kpi-note">{note}</div>
    </div>
    """, unsafe_allow_html=True)


def render_agent(name, description):

    st.markdown(f"""
    <div class="agent-row">
        🔵 <b>{name}</b>
        <span class="pending">Not connected</span>
        <br>
        <span class="small-text">{description}</span>
    </div>
    """, unsafe_allow_html=True)


def render_stage(number, name):

    st.markdown(f"""
    <div class="stage-row">
        <b>{number}.</b> {name}
    </div>
    """, unsafe_allow_html=True)


# =====================================================
# API: HOSPITAL SUMMARY
# =====================================================

def fetch_hospital_summary():

    try:

        response = requests.get(
            HOSPITAL_SUMMARY_ENDPOINT,
            timeout=10
        )

        response.raise_for_status()

        return response.json()

    except requests.exceptions.RequestException as error:

        st.warning(
            f"Hospital data unavailable: {error}"
        )

        return None


# =====================================================
# API: EMERGENCY COORDINATION
# =====================================================

def coordinate_emergency(goal):

    response = requests.post(
        EMERGENCY_ENDPOINT,
        json={"goal": goal},
        timeout=300
    )

    response.raise_for_status()

    return response.json()


# =====================================================
# DISPLAY EMERGENCY RESPONSE
# =====================================================

def render_emergency_response(result):

    st.divider()

    st.subheader("🤖 ReliefWeave AI Response")

    st.write(
        "**Goal Status:**",
        result.get("goal_status", "unknown")
    )

    final_response = result.get("final_response", "")

    if final_response:

        st.markdown("### Final Response")

        st.write(final_response)

    else:

        st.info("No final response was returned.")

    st.markdown("### Evidence Validation")

    st.write(
        "**Validation Status:**",
        result.get("validation_status", "unknown")
    )

    validation_reason = result.get(
        "validation_reason",
        ""
    )

    if validation_reason:

        st.write(validation_reason)

    with st.expander("View Analysis"):

        st.write(
            result.get(
                "analysis",
                "No analysis available."
            )
        )

    with st.expander("View Research Results"):

        st.json(
            result.get("research_results", [])
        )

    with st.expander("View Blocked Results"):

        st.json(
            result.get("blocked_results", [])
        )


# =====================================================
# DASHBOARD
# =====================================================

def render_dashboard(username="Coordinator", role="Coordinator"):

    load_styles()

    # ---------------- HEADER ----------------

    h1, h2, h3 = st.columns([2.5, 1.8, 1])

    with h1:

        st.markdown("""
        <div class="brand">🌍 ReliefWeave AI</div>
        <div class="small-text">
            Emergency Response Command Center
        </div>
        """, unsafe_allow_html=True)

    with h2:

        st.markdown("""
        <div class="disaster">
            🔴 Active Disaster: Flood – Chennai
        </div>
        """, unsafe_allow_html=True)

    with h3:

        st.markdown(
            f"**👤 {username}**<br>"
            f"<span class='small-text'>{role}</span>",
            unsafe_allow_html=True
        )

    st.caption(
        "Detect • Reason • Respond • Coordinate"
        f" | {datetime.now().strftime('%d %b %Y | %I:%M %p')}"
    )

    # ---------------- KPI CARDS ----------------

    st.markdown("#### Emergency Overview")

    hospital_data = fetch_hospital_summary()

    hospital_beds = "--"
    hospital_note = "Backend data unavailable"

    if hospital_data is not None:

        hospital_beds = hospital_data.get(
            "available_beds",
            "--"
        )

        hospital_note = (
            f"{hospital_data.get('total_hospitals', 0)} hospitals connected"
        )

    metrics = [
        ("🚨", "Active Incidents", "--", "#e34d70", "Awaiting backend data"),
        ("👥", "People Affected", "--", "#16a085", "Awaiting backend data"),
        ("🏥", "Available Hospital Beds", str(hospital_beds), "#2696d4", hospital_note),
        ("🏠", "Active Shelters", "--", "#9364d9", "Awaiting backend data"),
        ("📦", "Resources Deployed", "--", "#9a65db", "Awaiting backend data"),
        ("🌤️", "Chennai Weather", "--", "#2696d4", "Awaiting weather integration"),
    ]

    cols = st.columns(6)

    for col, metric in zip(cols, metrics):

        with col:

            render_kpi(*metric)

    st.write("")

    # ---------------- AI ASSISTANT + MAP ----------------

    assistant, map_col = st.columns([1, 1.5])

    with assistant:

        st.markdown("#### 🤖 Ask ReliefWeave AI")

        st.caption(
            "General | Resources | Hospitals | Impact"
        )

        question = st.text_area(
            "Emergency question",
            placeholder="Which areas in Chennai are most affected?",
            height=90,
            key="dashboard_question"
        )

        if st.button(
            "➤ Ask ReliefWeave AI",
            use_container_width=True
        ):

            if not question.strip():

                st.warning("Enter your question.")

            else:

                try:

                    with st.spinner(
                        "ReliefWeave AI is coordinating your emergency request..."
                    ):

                        result = coordinate_emergency(
                            question.strip()
                        )

                    st.session_state["emergency_result"] = result

                except requests.exceptions.Timeout:

                    st.error(
                        "Emergency coordination timed out. "
                        "Please check the backend logs."
                    )

                except requests.exceptions.ConnectionError:

                    st.error(
                        "Cannot connect to FastAPI. "
                        "Make sure Uvicorn is running on port 8000."
                    )

                except requests.exceptions.HTTPError as error:

                    details = (
                        error.response.text
                        if error.response is not None
                        else str(error)
                    )

                    st.error(
                        f"API request failed: {details}"
                    )

                except requests.exceptions.RequestException as error:

                    st.error(
                        f"API request failed: {error}"
                    )

                except Exception as error:

                    st.error(
                        f"Unexpected error: {error}"
                    )

        st.caption(
            "Powered by existing RAG and LangGraph agents."
        )

    with map_col:

        st.markdown("#### 📍 Chennai – Flood Impact Map")

        st.markdown("""
        <div class="map">
            <div class="map-title">🗺️ Chennai</div>
            <div>Geographic incident visualization</div>
            <div class="map-warning">
                Waiting for incident location data
            </div>
        </div>
        """, unsafe_allow_html=True)

    # ---------------- DISPLAY API RESPONSE ----------------

    if "emergency_result" in st.session_state:

        render_emergency_response(
            st.session_state["emergency_result"]
        )

    st.divider()

    # ---------------- AGENTS + RAG ----------------

    agent_col, rag_col = st.columns([1, 1.2])

    with agent_col:

        st.markdown("#### ⚙️ Agent Execution (LangGraph)")

        agents = [
            ("Supervisor Agent", "Coordinates overall response"),
            ("Incident Agent", "Analyzes incident details"),
            ("Resource Agent", "Plans resource allocation"),
            ("RAG Agent", "Retrieves relevant knowledge"),
            ("Impact Agent", "Assesses impact and risk"),
        ]

        for name, description in agents:

            render_agent(name, description)

    with rag_col:

        st.markdown("#### 🔎 Advanced RAG Pipeline")

        stages = [
            "Query Classification",
            "Query Decomposition",
            "Hybrid Retrieval (FAISS + BM25)",
            "Cross-Encoder Reranking",
            "CRAG / Self-RAG",
            "Answer Generation + Citations",
        ]

        for index, stage in enumerate(stages, start=1):

            render_stage(index, stage)

    st.divider()

    # ---------------- BOTTOM PANELS ----------------

    ragas, mcp, incidents = st.columns([1.1, 1, 1.2])

    with ragas:

        st.markdown("#### 📊 RAGAS Evaluation")

        for metric in [
            "Faithfulness",
            "Answer Relevancy",
            "Context Precision",
            "Context Recall",
        ]:

            st.markdown(
                f"""
                <div class="stage-row">
                    {metric}
                    <span class="pending">--</span>
                </div>
                """,
                unsafe_allow_html=True
            )

    with mcp:

        st.markdown("#### 🔌 MCP Tools")

        for tool in [
            "Weather API",
            "GIS / Map Service",
            "Government Alerts",
            "Resource Inventory",
        ]:

            st.markdown(
                f"""
                <div class="tool-row">
                    🔹 {tool}
                    <span class="pending">Unknown</span>
                </div>
                """,
                unsafe_allow_html=True
            )

    with incidents:

        st.markdown("#### 🚨 Latest Incidents")

        st.markdown("""
        <div class="incident-row">
            🔴 <b>High Risk</b><br>
            <span class="small-text">
                No live incident records connected
            </span>
        </div>

        <div class="incident-row">
            🟡 <b>Medium Risk</b><br>
            <span class="small-text">
                Waiting for incident updates
            </span>
        </div>
        """, unsafe_allow_html=True)

        if st.button(
            "View All Incidents",
            use_container_width=True
        ):

            st.session_state["selected_page"] = "Incidents"

            st.rerun()

    st.caption(
        "ReliefWeave AI | Emergency Response Command Center"
    )
