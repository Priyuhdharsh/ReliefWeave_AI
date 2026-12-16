
import streamlit as st

from frontend.components.dashboard import render_dashboard
from frontend.components.hospitals import render_hospitals


# =====================================================
# PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="ReliefWeave AI",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded"
)


# =====================================================
# SESSION STATE
# =====================================================

defaults = {
    "authenticated": False,
    "username": None,
    "role": None,
    "selected_page": "Dashboard",
}

for key, value in defaults.items():

    if key not in st.session_state:
        st.session_state[key] = value


# =====================================================
# ROLE-BASED NAVIGATION
# =====================================================

NAVIGATION = {

    "Coordinator": [
        "Dashboard",
        "Incidents",
        "Resources",
        "Hospitals",
        "Shelters",
        "AI Assistant",
        "Agent Monitor",
        "RAG Pipeline",
        "Evaluations",
        "Analytics",
        "Reports",
        "MCP Tools",
        "Settings",
        "Audit Logs",
        "Profile",
    ],

    "Hospital": [
        "Dashboard",
        "Incidents",
        "Resources",
        "Hospitals",
        "Shelters",
        "Reports",
        "Settings",
        "Profile",
    ],

    "Stakeholder": [
        "Dashboard",
        "Incidents",
        "Resources",
        "Hospitals",
        "Shelters",
        "Analytics",
        "Reports",
        "Settings",
        "Profile",
    ],
}


# =====================================================
# LOGIN PAGE
# =====================================================

def login_page():

    st.markdown(
        """
        <div style="text-align:center;padding-top:70px;">
            <h1 style="color:#c4b5fd;">
                🌍 ReliefWeave AI
            </h1>

            <p>
                Emergency Response Command Center
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

    _, center, _ = st.columns([1, 1.2, 1])

    with center:

        st.subheader("Sign In")

        username = st.text_input(
            "Username"
        )

        password = st.text_input(
            "Password",
            type="password"
        )

        role = st.selectbox(
            "Select Role",
            [
                "Coordinator",
                "Hospital",
                "Stakeholder"
            ]
        )

        if st.button(
            "Login",
            type="primary",
            use_container_width=True
        ):

            if not username.strip() or not password:

                st.error(
                    "Enter username and password."
                )

            else:

                # DEVELOPMENT-ONLY LOGIN
                # Replace with secure authentication service.

                st.session_state.authenticated = True

                st.session_state.username = username.strip()

                st.session_state.role = role

                st.session_state.selected_page = "Dashboard"

                st.rerun()


# =====================================================
# SIDEBAR NAVIGATION
# =====================================================

def render_sidebar():

    with st.sidebar:

        st.markdown(
            "## 🌍 ReliefWeave AI"
        )

        st.caption(
            "Emergency Response Platform"
        )

        st.divider()

        st.write(
            f"**User:** {st.session_state.username}"
        )

        st.write(
            f"**Role:** {st.session_state.role}"
        )

        st.divider()

        pages = NAVIGATION.get(
            st.session_state.role,
            ["Dashboard"]
        )

        if st.session_state.selected_page not in pages:

            st.session_state.selected_page = "Dashboard"

        selected = st.radio(
            "NAVIGATION",
            pages,
            index=pages.index(
                st.session_state.selected_page
            ),
            key="navigation_radio"
        )

        st.session_state.selected_page = selected

        st.divider()

        if st.button(
            "Logout",
            use_container_width=True
        ):

            st.session_state.authenticated = False

            st.session_state.username = None

            st.session_state.role = None

            st.session_state.selected_page = "Dashboard"

            st.rerun()

    return selected


# =====================================================
# PAGE ROUTER
# =====================================================

def render_page(selected_page):

    # -----------------------------------------------
    # DASHBOARD
    # -----------------------------------------------

    if selected_page == "Dashboard":

        render_dashboard(
            username=st.session_state.username,
            role=st.session_state.role
        )

    # -----------------------------------------------
    # HOSPITALS
    # -----------------------------------------------

    elif selected_page == "Hospitals":

        render_hospitals()

    # -----------------------------------------------
    # REMAINING MODULES
    # -----------------------------------------------

    else:

        st.title(selected_page)

        st.info(
            f"{selected_page} module is pending implementation."
        )


# =====================================================
# MAIN APPLICATION
# =====================================================

def main():

    if not st.session_state.authenticated:

        login_page()

        return

    selected_page = render_sidebar()

    render_page(selected_page)


# =====================================================
# APPLICATION ENTRY POINT
# =====================================================

if __name__ == "__main__":

    main()
