"""ReliefWeave AI Streamlit application entry point."""
# Streamlit may put the frontend/ directory, rather than the project root,
# at the front of sys.path when this file is launched directly.
import sys
from pathlib import Path

PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import streamlit as st

from frontend import api_client as api
from frontend.api_client import APIError
from frontend.components.dashboard import render_dashboard
from frontend.components.hospitals import render_hospitals
from frontend.components.data_modules import render_data_module

st.set_page_config(
    page_title="ReliefWeave AI",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded",
)

NAVIGATION = {
    "Coordinator": [
        "Dashboard", "Incidents", "Resources", "Hospitals", "Shelters",
        "AI Assistant", "Agent Monitor", "RAG Pipeline", "Evaluations",
        "Analytics", "Reports", "MCP Tools", "Settings", "Audit Logs", "Profile",
    ],
    "Hospital": [
        "Dashboard", "Incidents", "Resources", "Hospitals", "Shelters",
        "Reports", "Settings", "Profile",
    ],
    "Stakeholder": [
        "Dashboard", "Incidents", "Resources", "Hospitals", "Shelters",
        "Analytics", "Reports", "Settings", "Profile",
    ],
}

for key, default in {
    "authenticated": False,
    "username": None,
    "role": None,
    "selected_page": "Dashboard",
}.items():
    if key not in st.session_state:
        st.session_state[key] = default


def login_page():
    st.markdown(
        """
        <div style="text-align:center;padding-top:65px;">
            <h1 style="color:#8b72e8;">🌍 ReliefWeave AI</h1>
            <p>Emergency Response Command Center</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    _, center, _ = st.columns([1, 1.2, 1])
    with center:
        st.subheader("Sign in")
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login", type="primary", use_container_width=True)
        if submitted:
            if not username.strip() or not password:
                st.error("Enter your username and password.")
                return
            try:
                api.login(username.strip(), password)
                st.session_state.selected_page = "Dashboard"
                st.success("Login successful.")
                st.rerun()
            except APIError as error:
                st.error("Invalid username or password." if error.status_code == 401 else error.message)


def render_sidebar():
    with st.sidebar:
        st.markdown("## 🌍 ReliefWeave AI")
        st.caption("Emergency Response Platform")
        st.divider()
        st.write(f"**User:** {st.session_state.username}")
        st.write(f"**Role:** {st.session_state.role}")
        pages = NAVIGATION.get(st.session_state.role, ["Dashboard"])
        if st.session_state.selected_page not in pages:
            st.session_state.selected_page = "Dashboard"
        selected = st.radio(
            "NAVIGATION",
            pages,
            index=pages.index(st.session_state.selected_page),
            key="navigation_radio",
        )
        st.session_state.selected_page = selected
        st.divider()
        if st.button("Logout", use_container_width=True):
            api.clear_session()
            st.rerun()
    return selected


def render_ai_assistant():
    st.title("🤖 AI Emergency Assistant")
    st.caption("Submit an emergency coordination goal to the authenticated AI workflow.")
    with st.form("emergency_coordination_form"):
        goal = st.text_area("Emergency coordination goal", placeholder="Describe the emergency and the coordination outcome required.", height=140)
        submit = st.form_submit_button("Coordinate emergency", type="primary")
    if submit:
        if len(goal.strip()) < 10:
            st.error("Please provide a goal containing at least 10 characters.")
            return
        try:
            result = api.post("/emergency/coordinate", {"goal": goal.strip()})
            st.subheader("AI response")
            st.write("**Goal status:**", result.get("goal_status", "unknown"))
            st.write(result.get("final_response", "No final response returned."))
            with st.expander("Analysis and validation"):
                st.write("**Analysis**")
                st.write(result.get("analysis", ""))
                st.write("**Validation status**")
                st.write(result.get("validation_status", "unknown"))
                st.write(result.get("validation_reason", ""))
        except APIError as error:
            st.error(f"API error ({error.status_code}): {error.message}")


def render_placeholder(page):
    descriptions = {
        "Agent Monitor": "Agent execution monitoring will be connected when the backend exposes agent-monitor endpoints.",
        "RAG Pipeline": "RAG pipeline diagnostics will be connected when the backend exposes pipeline endpoints.",
        "Evaluations": "Evaluation records will be connected when evaluation endpoints are available.",
        "Analytics": "Analytics visualizations will be connected when analytics endpoints are available.",
        "Reports": "Report generation and download workflows are not yet exposed by the current API.",
        "MCP Tools": "MCP tool execution and status will be connected when MCP endpoints are exposed.",
        "Settings": "Account and platform settings.",
        "Audit Logs": "Audit log viewing requires an audit-log API endpoint.",
        "Profile": "Your authenticated account profile.",
    }
    st.title(page)
    if page == "Profile":
        user = st.session_state.get("user", {})
        st.json(user)
    else:
        st.info(descriptions.get(page, "This module is not connected to the current API yet."))


def render_page(page):
    role = st.session_state.role
    if page == "Dashboard":
        render_dashboard(st.session_state.username, role)
    elif page == "Hospitals":
        render_hospitals(role)
    elif page in ("Incidents", "Resources", "Shelters"):
        render_data_module(page, role)
    elif page == "AI Assistant":
        render_ai_assistant()
    else:
        render_placeholder(page)


def main():
    if not st.session_state.get("authenticated") or not st.session_state.get("access_token"):
        login_page()
        return

    # Revalidate the token and role against the backend on each app rerun.
    try:
        api.current_user()
    except APIError as error:
        api.clear_session()
        st.warning(error.message)
        st.rerun()
        return

    selected_page = render_sidebar()
    render_page(selected_page)


if __name__ == "__main__":
    main()
