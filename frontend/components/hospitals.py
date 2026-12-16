
import streamlit as st
import requests
import textwrap

# =====================================================
# CONFIGURATION
# =====================================================

API_BASE_URL = "http://127.0.0.1:8000"

HOSPITALS_ENDPOINT = f"{API_BASE_URL}/hospitals"
CREATE_HOSPITAL_ENDPOINT = f"{API_BASE_URL}/hospital"
UPDATE_CAPACITY_ENDPOINT = f"{API_BASE_URL}/hospital/capacity"


# =====================================================
# API FUNCTIONS
# =====================================================

def fetch_hospitals():

    response = requests.get(
        HOSPITALS_ENDPOINT,
        timeout=10
    )

    response.raise_for_status()

    return response.json()


def create_hospital(
    hospital_name,
    total_beds,
    available_beds
):

    payload = {
        "hospital_name": hospital_name,
        "total_beds": total_beds,
        "available_beds": available_beds
    }

    response = requests.post(
        CREATE_HOSPITAL_ENDPOINT,
        json=payload,
        timeout=10
    )

    response.raise_for_status()

    return response.json()


def update_capacity(
    hospital_id,
    available_beds
):

    payload = {
        "hospital_id": hospital_id,
        "available_beds": available_beds
    }

    response = requests.patch(
        UPDATE_CAPACITY_ENDPOINT,
        json=payload,
        timeout=10
    )

    response.raise_for_status()

    return response.json()


# =====================================================
# STYLING
# =====================================================

def load_hospital_styles():

    st.markdown("""
    <style>

    .hospital-card {
        background: #211e3e;
        border: 1px solid #393454;
        border-radius: 10px;
        padding: 18px;
        min-height: 115px;
    }

    .hospital-label {
        color: #c8c2e3;
        font-size: 13px;
    }

    .hospital-value {
        color: white;
        font-size: 28px;
        font-weight: 800;
        margin-top: 8px;
    }

    .hospital-subtitle {
        color: #aaa5c8;
        font-size: 11px;
    }

    </style>
    """, unsafe_allow_html=True)


# =====================================================
# KPI COMPONENT
# =====================================================

def render_hospital_kpi(label, value, description, color):

    html = textwrap.dedent(f"""
        <div class="hospital-card"
             style="border-left:4px solid {color};">
            <div class="hospital-label">{label}</div>
            <div class="hospital-value">{value}</div>
            <div class="hospital-subtitle">{description}</div>
        </div>
    """)

    st.markdown(html, unsafe_allow_html=True)


# =====================================================
# ERROR HANDLING
# =====================================================

def show_api_error(error):

    if isinstance(
        error,
        requests.exceptions.ConnectionError
    ):

        st.error(
            "Cannot connect to FastAPI. "
            "Please check whether the backend is running."
        )

    elif isinstance(
        error,
        requests.exceptions.Timeout
    ):

        st.error("Hospital API request timed out.")

    elif isinstance(
        error,
        requests.exceptions.HTTPError
    ):

        response = error.response

        if response is not None:

            try:
                detail = response.json().get(
                    "detail",
                    response.text
                )
            except ValueError:
                detail = response.text

            st.error(
                f"API Error ({response.status_code}): {detail}"
            )

        else:
            st.error(str(error))

    else:

        st.error(f"Unexpected error: {error}")


# =====================================================
# HOSPITAL TABLE
# =====================================================

def render_hospital_table(hospitals):

    st.markdown("### 🏥 Hospital Directory")

    if not hospitals:

        st.info(
            "No hospitals registered yet. "
            "Use Register Hospital to add one."
        )

        return

    rows = []

    for hospital in hospitals:

        total = hospital["total_beds"]
        available = hospital["available_beds"]

        rows.append({
            "Hospital ID": hospital["hospital_id"],
            "Hospital Name": hospital["hospital_name"],
            "Total Beds": total,
            "Available Beds": available,
            "Occupied Beds": total - available,
            "Status": hospital["status"]
        })

    st.dataframe(
        rows,
        use_container_width=True,
        hide_index=True
    )


# =====================================================
# REGISTER HOSPITAL
# =====================================================

def render_register_hospital():

    with st.expander(
        "➕ Register New Hospital",
        expanded=False
    ):

        with st.form("register_hospital_form"):

            hospital_name = st.text_input(
                "Hospital Name",
                placeholder="Enter hospital name"
            )

            col1, col2 = st.columns(2)

            with col1:

                total_beds = st.number_input(
                    "Total Beds",
                    min_value=1,
                    value=100,
                    step=1
                )

            with col2:

                available_beds = st.number_input(
                    "Available Beds",
                    min_value=0,
                    value=50,
                    step=1
                )

            submitted = st.form_submit_button(
                "Register Hospital",
                type="primary",
                use_container_width=True
            )

            if submitted:

                if not hospital_name.strip():

                    st.error("Hospital name is required.")

                elif available_beds > total_beds:

                    st.error(
                        "Available beds cannot exceed total beds."
                    )

                else:

                    try:

                        result = create_hospital(
                            hospital_name.strip(),
                            int(total_beds),
                            int(available_beds)
                        )

                        st.success(
                            result.get(
                                "message",
                                "Hospital registered successfully."
                            )
                        )

                        st.rerun()

                    except requests.exceptions.RequestException as error:

                        show_api_error(error)


# =====================================================
# UPDATE HOSPITAL CAPACITY
# =====================================================

def render_update_capacity(hospitals):

    with st.expander(
        "🛏️ Update Hospital Bed Capacity",
        expanded=False
    ):

        if not hospitals:

            st.info("No hospitals available to update.")

            return

        hospital_options = {
            f"{h['hospital_name']} (ID: {h['hospital_id']})":
                h
            for h in hospitals
        }

        with st.form("update_hospital_capacity_form"):

            selected = st.selectbox(
                "Select Hospital",
                list(hospital_options.keys())
            )

            hospital = hospital_options[selected]

            st.caption(
                f"Total beds: {hospital['total_beds']} | "
                f"Currently available: {hospital['available_beds']}"
            )

            available_beds = st.number_input(
                "New Available Beds",
                min_value=0,
                max_value=int(hospital["total_beds"]),
                value=int(hospital["available_beds"]),
                step=1
            )

            submitted = st.form_submit_button(
                "Update Capacity",
                type="primary",
                use_container_width=True
            )

            if submitted:

                try:

                    result = update_capacity(
                        hospital["hospital_id"],
                        int(available_beds)
                    )

                    st.success(
                        result.get(
                            "message",
                            "Hospital capacity updated successfully."
                        )
                    )

                    st.rerun()

                except requests.exceptions.RequestException as error:

                    show_api_error(error)


# =====================================================
# MAIN HOSPITAL PAGE
# =====================================================

def render_hospitals():

    load_hospital_styles()

    st.title("🏥 Hospital Management")

    st.caption(
        "Monitor hospital availability, manage bed capacity "
        "and register healthcare facilities."
    )

    # ---------------- REFRESH ----------------

    if st.button("🔄 Refresh Hospital Data"):

        st.rerun()

    # ---------------- FETCH DATA ----------------

    try:

        hospitals = fetch_hospitals()

    except requests.exceptions.RequestException as error:

        show_api_error(error)

        return

    # ---------------- CALCULATE METRICS ----------------

    total_hospitals = len(hospitals)

    total_beds = sum(
        hospital["total_beds"]
        for hospital in hospitals
    )

    available_beds = sum(
        hospital["available_beds"]
        for hospital in hospitals
    )

    occupied_beds = total_beds - available_beds

    # ---------------- KPI CARDS ----------------

    st.markdown("### Hospital Overview")

    col1, col2, col3, col4 = st.columns(4)

    with col1:

        render_hospital_kpi(
            "Total Hospitals",
            total_hospitals,
            "Registered facilities",
            "#2696d4"
        )

    with col2:

        render_hospital_kpi(
            "Total Beds",
            total_beds,
            "Combined capacity",
            "#9364d9"
        )

    with col3:

        render_hospital_kpi(
            "Available Beds",
            available_beds,
            "Currently available",
            "#16a085"
        )

    with col4:

        render_hospital_kpi(
            "Occupied Beds",
            occupied_beds,
            "Currently occupied",
            "#e34d70"
        )

    st.write("")

    # ---------------- HOSPITAL DIRECTORY ----------------

    render_hospital_table(hospitals)

    st.divider()

    # ---------------- MANAGEMENT FORMS ----------------

    render_register_hospital()

    render_update_capacity(hospitals)

    st.divider()

    st.caption(
        "ReliefWeave AI | Hospital Management"
    )
