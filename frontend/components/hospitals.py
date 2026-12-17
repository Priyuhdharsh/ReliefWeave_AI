
"""Hospital management UI backed by authenticated FastAPI endpoints."""

import streamlit as st
from frontend import api_client as api
from frontend.api_client import APIError


def render_hospitals(role):
    st.title("🏥 Hospital Management")
    st.caption(
        "Hospital visibility and updates are enforced by the backend. "
        "Enter coordinates only when verified; unlocated hospitals are not plotted."
    )

    try:
        hospitals = api.get("/hospitals") or []
        summary = api.get("/hospitals/summary") or {}
    except APIError as error:
        st.error(f"API error ({error.status_code}): {error.message}")
        return

    columns = st.columns(4)
    metrics = [
        ("Hospitals", summary.get("total_hospitals", len(hospitals))),
        ("Total beds", summary.get(
            "total_beds",
            sum(h.get("total_beds", 0) for h in hospitals)
        )),
        ("Available beds", summary.get(
            "available_beds",
            sum(h.get("available_beds", 0) for h in hospitals)
        )),
        ("Occupied beds", summary.get("occupied_beds", 0)),
    ]

    for column, (label, value) in zip(columns, metrics):
        column.metric(label, value)

    st.subheader("Hospital directory")

    if hospitals:
        st.dataframe(hospitals, use_container_width=True, hide_index=True)
    else:
        st.info("No hospitals are registered.")

    # REGISTER HOSPITAL
    if role == "Coordinator":
        with st.expander("Register hospital", expanded=False):

            # Checkbox is OUTSIDE the form so Streamlit reruns immediately.
            add_coordinates = st.checkbox(
                "Add verified map coordinates",
                value=False,
                key="hospital_create_coords"
            )

            with st.form("register_hospital_form"):
                name = st.text_input("Hospital name")
                total = st.number_input(
                    "Total beds", min_value=1, value=100
                )
                available = st.number_input(
                    "Available beds", min_value=0, value=50
                )

                latitude = st.number_input(
                    "Latitude",
                    min_value=-90.0,
                    max_value=90.0,
                    value=0.0,
                    format="%.6f",
                    disabled=not add_coordinates,
                    key="hospital_create_lat"
                )

                longitude = st.number_input(
                    "Longitude",
                    min_value=-180.0,
                    max_value=180.0,
                    value=0.0,
                    format="%.6f",
                    disabled=not add_coordinates,
                    key="hospital_create_lon"
                )

                submit = st.form_submit_button(
                    "Register hospital", type="primary"
                )

            if submit:
                if not name.strip():
                    st.error("Hospital name is required.")
                elif available > total:
                    st.error("Available beds cannot exceed total beds.")
                elif add_coordinates and latitude == 0 and longitude == 0:
                    st.error(
                        "Enter the hospital's verified coordinates; "
                        "(0, 0) is not accepted."
                    )
                else:
                    try:
                        api.post("/hospital", {
                            "hospital_name": name.strip(),
                            "total_beds": int(total),
                            "available_beds": int(available),
                            "latitude": float(latitude) if add_coordinates else None,
                            "longitude": float(longitude) if add_coordinates else None,
                        })
                        st.success("Hospital registered.")
                        st.rerun()
                    except APIError as error:
                        st.error(
                            f"API error ({error.status_code}): {error.message}"
                        )

    # UPDATE HOSPITAL
    if hospitals and role in ("Coordinator", "Hospital"):
        st.divider()
        st.subheader("Update hospital")

        options = {
            f"{h['hospital_name']} (ID: {h['hospital_id']})": h
            for h in hospitals
        }

        label = st.selectbox(
            "Select hospital",
            list(options),
            key="hospital_update_select"
        )
        hospital = options[label]
        hospital_id = hospital["hospital_id"]

        has_coords = (
            hospital.get("latitude") is not None
            and hospital.get("longitude") is not None
        )

        # Checkbox OUTSIDE the form for immediate rerun.
        add_coordinates = st.checkbox(
            "Set verified map coordinates",
            value=has_coords,
            key=f"hospital_update_coords_{hospital_id}"
        )

        with st.form("hospital_update_form"):
            name = st.text_input(
                "Hospital name",
                value=hospital["hospital_name"]
            )

            total = st.number_input(
                "Total beds",
                min_value=1,
                value=int(hospital["total_beds"])
            )

            available = st.number_input(
                "Available beds",
                min_value=0,
                max_value=int(total),
                value=min(int(hospital["available_beds"]), int(total))
            )

            latitude = st.number_input(
                "Latitude",
                min_value=-90.0,
                max_value=90.0,
                value=float(hospital.get("latitude") or 13.0827),
                format="%.6f",
                disabled=not add_coordinates,
                key=f"hospital_update_lat_{hospital_id}"
            )

            longitude = st.number_input(
                "Longitude",
                min_value=-180.0,
                max_value=180.0,
                value=float(hospital.get("longitude") or 80.2707),
                format="%.6f",
                disabled=not add_coordinates,
                key=f"hospital_update_lon_{hospital_id}"
            )

            submit = st.form_submit_button(
                "Update hospital", type="primary"
            )

        if submit:
            if not name.strip():
                st.error("Hospital name is required.")
            elif available > total:
                st.error("Available beds cannot exceed total beds.")
            elif add_coordinates and latitude == 0 and longitude == 0:
                st.error(
                    "Enter the hospital's verified coordinates; "
                    "(0, 0) is not accepted."
                )
            else:
                try:
                    api.patch(f"/hospital/{hospital_id}", {
                        "hospital_name": name.strip(),
                        "total_beds": int(total),
                        "available_beds": int(available),
                        "latitude": float(latitude) if add_coordinates else None,
                        "longitude": float(longitude) if add_coordinates else None,
                    })
                    st.success("Hospital details updated.")
                    st.rerun()
                except APIError as error:
                    st.error(
                        f"API error ({error.status_code}): {error.message}"
                    )
