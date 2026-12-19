"""Evidence page: upload, preview and analyse images, short videos and documents."""

import streamlit as st

from frontend import api_client as api
from frontend.api_client import APIError

UPLOAD_ROLES = {"Coordinator", "Hospital"}
TYPE_LABELS = {"image": "Image", "video": "Video", "document": "Document"}
STATUS_LABELS = {
    "not_analyzed": "Not analysed",
    "completed": "Analysed",
    "failed": "Analysis failed",
    "unavailable": "Analysis unavailable",
}


def _size(num_bytes):
    if num_bytes >= 1024 * 1024:
        return f"{num_bytes / (1024 * 1024):.1f} MB"
    return f"{max(num_bytes // 1024, 1)} KB"


def _incident_choices():
    try:
        incidents = api.get("/incidents") or []
    except APIError:
        return {}
    return {f"#{i['incident_id']} · {i['title']}": i["incident_id"] for i in incidents}


def _upload_form(incident_choices, supported):
    extensions = [e.lstrip(".") for e in supported.get("extensions", [])]
    limits = supported.get("limits_mb", {})
    with st.expander("Upload evidence", expanded=False):
        st.caption(
            "Images up to 10 MB, short videos up to 25 MB, and PDF, DOCX or TXT "
            "documents. Files are checked on the server before they are stored."
        )
        with st.form("evidence_upload_form", clear_on_submit=True):
            uploaded = st.file_uploader("File", type=extensions or None)
            link = st.selectbox("Link to incident (optional)", ["None", *incident_choices])
            note = st.text_input("Note (optional)", max_chars=500)
            submitted = st.form_submit_button("Upload", type="primary")

        if submitted:
            if uploaded is None:
                st.warning("Choose a file to upload.")
                return
            try:
                api.post_file(
                    "/attachments",
                    uploaded.name,
                    uploaded.getvalue(),
                    {
                        **({"incident_id": incident_choices[link]} if link != "None" else {}),
                        **({"note": note} if note.strip() else {}),
                    },
                )
                st.success(f"{uploaded.name} uploaded.")
                st.rerun()
            except APIError as error:
                st.error(error.message)
        if limits:
            st.caption("Limits: " + ", ".join(f".{k.lstrip('.')} {v} MB" for k, v in limits.items()))


def _preview(item):
    try:
        content = api.get_bytes(f"/attachments/{item['attachment_id']}/file")
    except APIError as error:
        st.error(f"The file could not be loaded: {error.message}")
        return None
    kind = item["media_type"]
    if kind == "image":
        st.image(content, caption=item["original_name"], width="stretch")
    elif kind == "video":
        st.video(content)
    else:
        st.info("Documents are not previewed in the browser. Use download to open the file.")
    return content


def _analysis_panel(item, role):
    st.markdown("**AI analysis**")
    status = item.get("analysis_status", "not_analyzed")
    if item.get("ai_summary"):
        label = STATUS_LABELS.get(status, status)
        if status == "completed":
            st.caption(
                "AI-generated and advisory. Check it against the original evidence "
                "before acting on it."
            )
            st.write(item["ai_summary"])
        else:
            st.warning(f"{label}: {item['ai_summary']}")
    else:
        st.caption("This file has not been analysed yet.")

    if role == "Coordinator":
        if st.button(
            "Re-run AI analysis" if item.get("ai_summary") else "Analyse with AI",
            key=f"analyze_{item['attachment_id']}",
        ):
            with st.spinner("Analysing evidence…"):
                try:
                    api.post_action(f"/attachments/{item['attachment_id']}/analyze")
                    st.rerun()
                except APIError as error:
                    st.error(error.message)


def render_evidence(role):
    st.markdown("<div class='rw-kicker'>MULTIMODAL EVIDENCE</div>", unsafe_allow_html=True)
    st.title("Evidence")
    st.caption(
        "Photos, short video clips and documents from the field. Link them to an "
        "incident and, as a Coordinator, ask the AI for an advisory summary."
    )

    incident_choices = _incident_choices()

    try:
        supported = api.get("/attachments/types") or {}
    except APIError:
        supported = {}

    if role in UPLOAD_ROLES:
        _upload_form(incident_choices, supported)
    else:
        st.caption("Your role has read-only access to evidence.")

    filter_label = st.selectbox("Show evidence for", ["All evidence", *incident_choices])
    params = {}
    if filter_label != "All evidence":
        params["incident_id"] = incident_choices[filter_label]

    try:
        items = api.get("/attachments", params=params) or []
    except APIError as error:
        st.error(f"API error ({error.status_code}): {error.message}")
        return

    if not items:
        st.info("No evidence has been uploaded yet.")
        return

    incident_names = {v: k for k, v in incident_choices.items()}
    st.dataframe(
        [
            {
                "ID": i["attachment_id"],
                "File": i["original_name"],
                "Type": TYPE_LABELS.get(i["media_type"], i["media_type"]),
                "Size": _size(i["size_bytes"]),
                "Incident": incident_names.get(i["incident_id"], "—"),
                "Uploaded by": i["uploaded_by"],
                "AI analysis": STATUS_LABELS.get(i["analysis_status"], i["analysis_status"]),
            }
            for i in items
        ],
        width="stretch",
        hide_index=True,
    )

    options = {f"#{i['attachment_id']} · {i['original_name']}": i for i in items}
    chosen = options[st.selectbox("Open evidence", list(options))]

    left, right = st.columns([1.2, 1], gap="medium")
    with left, st.container(border=True):
        content = _preview(chosen)
        if content is not None:
            st.download_button(
                "↓  Download file",
                content,
                file_name=chosen["original_name"],
                mime=chosen["mime_type"],
                key=f"download_{chosen['attachment_id']}",
            )
    with right, st.container(border=True):
        st.markdown(f"**{chosen['original_name']}**")
        st.caption(
            f"{TYPE_LABELS.get(chosen['media_type'])} · {_size(chosen['size_bytes'])} · "
            f"uploaded by {chosen['uploaded_by']}"
        )
        if chosen.get("note"):
            st.write(f"Note: {chosen['note']}")
        _analysis_panel(chosen, role)

        if role == "Coordinator":
            st.divider()
            confirm = st.checkbox("Confirm deletion", key=f"confirm_{chosen['attachment_id']}")
            if st.button("Delete evidence", disabled=not confirm, key=f"delete_{chosen['attachment_id']}"):
                try:
                    api.delete(f"/attachments/{chosen['attachment_id']}")
                    st.rerun()
                except APIError as error:
                    st.error(error.message)
