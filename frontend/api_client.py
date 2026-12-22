"""Centralized authenticated client for the ReliefWeave FastAPI backend."""
import os
import requests
import streamlit as st

DEFAULT_API_BASE_URL = "http://127.0.0.1:8000"


class APIError(Exception):
    def __init__(self, status_code, message):
        self.status_code = status_code
        self.message = message
        super().__init__(message)


def api_base_url():
    return os.getenv("RW_API_BASE_URL", DEFAULT_API_BASE_URL).rstrip("/")


def _request(method, path, *, authenticated=True, **kwargs):
    headers = kwargs.pop("headers", {})
    raw = kwargs.pop("raw", False)
    if authenticated:
        token = st.session_state.get("access_token")
        if not token:
            raise APIError(401, "Your session has expired. Please sign in again.")
        headers["Authorization"] = f"Bearer {token}"

    try:
        response = requests.request(
            method,
            f"{api_base_url()}{path}",
            headers=headers,
            timeout=kwargs.pop(
                "timeout",
                int(os.getenv("RW_API_TIMEOUT_SECONDS", "180"))
                if path == "/emergency/coordinate" else 30,
            ),
            **kwargs,
        )
    except requests.exceptions.ConnectionError as exc:
        raise APIError(0, "Cannot connect to the ReliefWeave API. Check that FastAPI is running.") from exc
    except requests.exceptions.Timeout as exc:
        raise APIError(0, "The API request timed out. Please try again.") from exc
    except requests.exceptions.RequestException as exc:
        raise APIError(0, "The API request could not be completed.") from exc

    if response.status_code == 401 and authenticated:
        clear_session()
        raise APIError(401, "Your session is no longer valid. Please sign in again.")
    if not response.ok:
        try:
            payload = response.json()
            detail = payload.get("detail", "The request was rejected.")
        except (ValueError, AttributeError):
            detail = "The request was rejected."
        if not isinstance(detail, str):
            detail = "The request was rejected."
        raise APIError(response.status_code, detail)

    if raw:
        return response.content
    if response.status_code == 204 or not response.content:
        return None
    try:
        return response.json()
    except ValueError:
        return response.text


def login(username, password):
    result = _request(
        "POST",
        "/auth/login",
        authenticated=False,
        json={"username": username, "password": password},
    )
    st.session_state.access_token = result["access_token"]
    st.session_state.token_type = result.get("token_type", "bearer")
    # Trust the API response, not a role selected by the user.
    current_user()
    return result


def current_user():
    user = _request("GET", "/auth/me")
    st.session_state.user = user
    st.session_state.username = user["username"]
    st.session_state.role = user["role"]
    st.session_state.hospital_id = user.get("hospital_id")
    st.session_state.authenticated = True
    return user


def clear_session():
    for key in (
        "access_token", "token_type", "user", "username", "role",
        "hospital_id", "authenticated", "selected_page",
    ):
        st.session_state.pop(key, None)
    st.session_state.authenticated = False
    st.session_state.selected_page = "Dashboard"


def get(path, params=None):
    return _request("GET", path, params=params)


def post(path, payload):
    # Agentic coordination can take longer than CRUD requests while models load
    # or retrieval/reranking runs. Keep the timeout configurable via environment.
    return _request("POST", path, json=payload)


def patch(path, payload):
    return _request("PATCH", path, json=payload)


def delete(path):
    return _request("DELETE", path)


def post_file(path, file_name, file_bytes, data=None):
    """Upload one file as multipart form data (evidence uploads)."""
    return _request(
        "POST",
        path,
        files={"file": (file_name, file_bytes)},
        data=data or {},
        timeout=120,
    )


def post_action(path):
    """POST with no body, for long-running actions such as AI analysis."""
    return _request("POST", path, timeout=int(os.getenv("RW_API_TIMEOUT_SECONDS", "180")))


def get_bytes(path):
    """Download a binary response, such as an uploaded evidence file."""
    return _request("GET", path, raw=True, timeout=120)
