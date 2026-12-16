"""Live operational dashboard."""
import streamlit as st
from frontend import api_client as api
from frontend.api_client import APIError


def render_dashboard(username="User", role="Stakeholder"):
    st.title("🌍 ReliefWeave AI")
    st.caption(f"Emergency Response Command Center · Welcome, {username}")

    try:
        hospital = api.get("/hospitals/summary") or {}
        incidents = api.get("/incidents") or []
        resources = api.get("/resources") or []
        shelters = api.get("/shelters") or []
    except APIError as error:
        st.error(f"Dashboard data could not be loaded ({error.status_code}): {error.message}")
        return

    metrics = [
        ("Hospitals", hospital.get("total_hospitals", 0)),
        ("Available beds", hospital.get("available_beds", 0)),
        ("Active incidents", sum(1 for item in incidents if str(item.get("status", "")).upper() not in ("RESOLVED", "CLOSED"))),
        ("Resources", len(resources)),
        ("Shelters", len(shelters)),
    ]
    cols = st.columns(len(metrics))
    for col, (label, value) in zip(cols, metrics):
        col.metric(label, value)

    left, right = st.columns(2)
    with left:
        st.subheader("Recent incidents")
        if incidents:
            st.dataframe(incidents[:5], use_container_width=True, hide_index=True)
        else:
            st.info("No incidents reported.")
    with right:
        st.subheader("Resource availability")
        if resources:
            st.dataframe(resources[:5], use_container_width=True, hide_index=True)
        else:
            st.info("No resources registered.")

    st.subheader("Shelter overview")
    if shelters:
        st.dataframe(shelters[:5], use_container_width=True, hide_index=True)
    else:
        st.info("No shelters registered.")
