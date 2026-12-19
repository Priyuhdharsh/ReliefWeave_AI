"""Attachment controls and results for the AI Emergency Assistant."""

import streamlit as st

from frontend import api_client as api
from frontend.api_client import APIError

MAX_FILES = 5
TYPE_LABELS = {"image": "Image", "video": "Video", "document": "Document"}
STATUS_LABELS = {
    "used": "Used by all agents",
    "failed": "Could not be processed",
    "unavailable": "Not available",
}


def _nonce():
    return st.session_state.setdefault("ai_attach_nonce", 0)


def reset_attach_panel():
    """Clear the pickers after a request by giving them new widget keys."""
    st.session_state.ai_attach_nonce = _nonce() + 1


def render_attach_panel():
    """Show the attach controls. Returns (existing_ids, new_files)."""
    nonce = _nonce()
    try:
        existing = api.get("/attachments") or []
        supported = api.get("/attachments/types") or {}
    except APIError:
        existing, supported = [], {}

    options = {f"#{i['attachment_id']} · {i['original_name']}": i["attachment_id"] for i in existing}
    extensions = [e.lstrip(".") for e in supported.get("extensions", [])]

    with st.expander("Attach evidence (photos, short videos, documents)", expanded=False):
        st.caption(
            f"Up to {MAX_FILES} files per request. Each file is converted to text by AI "
            "and shared with every agent: planning, research, analysis and validation. "
            "Extracted text is unverified."
        )
        chosen = st.multiselect(
            "Use evidence already uploaded",
            list(options),
            max_selections=MAX_FILES,
            key=f"ai_attach_existing_{nonce}",
        )
        new_files = st.file_uploader(
            "Or upload new files",
            type=extensions or None,
            accept_multiple_files=True,
            key=f"ai_attach_new_{nonce}",
        )
        total = len(chosen) + len(new_files or [])
        if total > MAX_FILES:
            st.warning(f"Attach at most {MAX_FILES} files. Remove {total - MAX_FILES}.")
        elif total:
            st.info(f"{total} file(s) will be sent with your next message.")

    return [options[label] for label in chosen], list(new_files or [])


def upload_new_files(files):
    """Upload new files and return their ids. Raises APIError on failure."""
    ids = []
    for file in files:
        result = api.post_file("/attachments", file.name, file.getvalue())
        ids.append(result["attachment_id"])
    return ids


def render_media_results(result):
    """Show what was extracted from the uploads and given to the agents."""
    items = result.get("media_evidence") or []
    if not items:
        return
    with st.container(border=True):
        st.markdown("**Uploaded evidence processed**")
        st.caption(
            "AI-extracted and unverified. This text was given to the Supervisor, "
            "Research, Analysis and Validation agents."
        )
        for item in items:
            label = f"{item['name']} · {TYPE_LABELS.get(item['media_type'], item['media_type'])} · {STATUS_LABELS.get(item['status'], item['status'])}"
            with st.expander(label):
                if item["status"] == "used":
                    st.write(item.get("extracted_text") or "")
                    if item.get("reused_analysis"):
                        st.caption("Reused an earlier analysis of this file.")
                else:
                    st.warning(item.get("message") or "This file could not be processed.")
