"""Reusable data pages for incidents, resources and shelters."""
import streamlit as st
from frontend import api_client as api
from frontend.api_client import APIError

MODULES = {
    "Incidents": {
        "path": "/incidents",
        "id": "incident_id",
        "name": "title",
        "fields": [
            ("title", "Title", "text"),
            ("description", "Description", "text"),
            ("location", "Location", "text"),
            ("severity", "Severity", "select", ["LOW", "MEDIUM", "HIGH", "CRITICAL"]),
            ("affected_people", "Affected people", "int"),
            ("status", "Status", "select", ["REPORTED", "IN_PROGRESS", "RESOLVED"]),
        ],
    },
    "Resources": {
        "path": "/resources",
        "id": "resource_id",
        "name": "resource_name",
        "fields": [
            ("resource_name", "Resource name", "text"),
            ("category", "Category", "text"),
            ("quantity", "Quantity", "int"),
            ("available_quantity", "Available quantity", "int"),
            ("location", "Location", "text"),
            ("status", "Status", "select", ["AVAILABLE", "LIMITED", "UNAVAILABLE"]),
        ],
    },
    "Shelters": {
        "path": "/shelters",
        "id": "shelter_id",
        "name": "Shelter name",
        "fields": [
            ("shelter_name", "Shelter name", "text"),
            ("location", "Location", "text"),
            ("capacity", "Capacity", "int"),
            ("occupied_count", "Occupied count", "int"),
            ("status", "Status", "select", ["OPEN", "FULL", "CLOSED"]),
        ],
    },
}


def _field_input(field, label, kind, existing=None, choices=None, key_prefix=""):
    value = (existing or {}).get(field)
    key = f"{key_prefix}_{field}"
    if kind == "int":
        return st.number_input(label, min_value=0, value=int(value or 0), step=1, key=key)
    if kind == "select":
        options = choices or []
        current = value if value in options else options[0]
        return st.selectbox(label, options, index=options.index(current), key=key)
    return st.text_input(label, value=str(value or ""), key=key)


def render_data_module(page, role):
    config = MODULES[page]
    st.title(page)
    st.caption(f"Live {page.lower()} data from the ReliefWeave API.")

    try:
        records = api.get(config["path"]) or []
    except APIError as error:
        st.error(f"API error ({error.status_code}): {error.message}")
        return

    if records:
        st.dataframe(records, use_container_width=True, hide_index=True)
    else:
        st.info(f"No {page.lower()} records are currently available.")

    can_write = role == "Coordinator"
    if not can_write:
        st.caption("Your role has read-only access to this module.")
        return

    st.divider()
    with st.expander(f"Create {page[:-1] if page != 'Resources' else 'Resource'}", expanded=False):
        with st.form(f"create_{page.lower()}_form"):
            values = {}
            for item in config["fields"]:
                field, label, kind, *extra = item
                values[field] = _field_input(field, label, kind, choices=extra[0] if extra else None, key_prefix=f"create_{page}")
            submitted = st.form_submit_button("Create", type="primary")
        if submitted:
            try:
                api.post(config["path"], values)
                st.success(f"{page[:-1]} created successfully.")
                st.rerun()
            except APIError as error:
                st.error(f"API error ({error.status_code}): {error.message}")

    if not records:
        return

    record_ids = [record[config["id"]] for record in records]
    selected_id = st.selectbox(f"Select {page[:-1]} to manage", record_ids, key=f"manage_{page}")
    selected = next(record for record in records if record[config["id"]] == selected_id)

    with st.expander(f"Update selected {page[:-1]}", expanded=False):
        with st.form(f"update_{page.lower()}_form"):
            updates = {}
            for item in config["fields"]:
                field, label, kind, *extra = item
                updates[field] = _field_input(
                    field, label, kind, existing=selected,
                    choices=extra[0] if extra else None,
                    key_prefix=f"update_{page}_{selected_id}",
                )
            submitted = st.form_submit_button("Save changes", type="primary")
        if submitted:
            try:
                api.patch(f"{config['path']}/{selected_id}", updates)
                st.success(f"{page[:-1]} updated successfully.")
                st.rerun()
            except APIError as error:
                st.error(f"API error ({error.status_code}): {error.message}")

    with st.expander(f"Delete selected {page[:-1]}", expanded=False):
        st.warning("Deletion is permanent.")
        confirm = st.checkbox("I understand and want to delete this record.", key=f"confirm_delete_{page}_{selected_id}")
        if st.button("Delete record", disabled=not confirm, key=f"delete_{page}_{selected_id}"):
            try:
                api.delete(f"{config['path']}/{selected_id}")
                st.success(f"{page[:-1]} deleted successfully.")
                st.rerun()
            except APIError as error:
                st.error(f"API error ({error.status_code}): {error.message}")
