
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
        "name": "shelter_name",
        "fields": [
            ("shelter_name", "Shelter name", "text"),
            ("location", "Location", "text"),
            ("latitude", "Latitude", "latitude"),
            ("longitude", "Longitude", "longitude"),
            ("capacity", "Capacity", "int"),
            ("occupied_count", "Occupied count", "int"),
            ("status", "Status", "select", ["OPEN", "FULL", "CLOSED"]),
        ],
    },
}


def _field_input(
    field,
    label,
    kind,
    existing=None,
    choices=None,
    key_prefix="",
    coordinates_enabled=False,
):
    value = (existing or {}).get(field)
    key = f"{key_prefix}_{field}"

    if kind == "int":
        return st.number_input(
            label,
            min_value=0,
            value=int(value or 0),
            step=1,
            key=key,
        )

    if kind == "select":
        options = choices or []
        current = value if value in options else options[0]
        return st.selectbox(
            label,
            options,
            index=options.index(current),
            key=key,
        )

    if kind in ("latitude", "longitude"):
        if not coordinates_enabled:
            return None

        if kind == "latitude":
            minimum, maximum = -90.0, 90.0
        else:
            minimum, maximum = -180.0, 180.0

        default = float(value) if value is not None else 0.0

        return st.number_input(
            label,
            min_value=minimum,
            max_value=maximum,
            value=default,
            format="%.6f",
            key=key,
        )

    return st.text_input(
        label,
        value=str(value or ""),
        key=key,
    )


def _validate_coordinates(values):
    latitude = values.get("latitude")
    longitude = values.get("longitude")

    if (latitude is None) != (longitude is None):
        st.error("Enter both latitude and longitude, or leave both unset.")
        return False

    if latitude is not None and latitude == 0 and longitude == 0:
        st.error(
            "(0, 0) is not accepted. "
            "Enter the shelter's verified coordinates."
        )
        return False

    return True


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

    # CREATE
    create_label = page[:-1] if page != "Resources" else "Resource"

    with st.expander(f"Create {create_label}", expanded=False):

        create_coordinates = False

        # IMPORTANT: Checkbox is outside st.form.
        # This allows Streamlit to rerun immediately.
        if page == "Shelters":
            create_coordinates = st.checkbox(
                "Add verified map coordinates",
                value=False,
                key="create_Shelters_coordinates_enabled",
            )

        with st.form(f"create_{page.lower()}_form"):
            values = {}

            for item in config["fields"]:
                field, label, kind, *extra = item

                values[field] = _field_input(
                    field,
                    label,
                    kind,
                    choices=extra[0] if extra else None,
                    key_prefix=f"create_{page}",
                    coordinates_enabled=create_coordinates,
                )

            submitted = st.form_submit_button(
                "Create",
                type="primary",
            )

        if submitted:
            if page == "Shelters" and not _validate_coordinates(values):
                return

            try:
                api.post(config["path"], values)
                st.success(f"{create_label} created successfully.")
                st.rerun()

            except APIError as error:
                st.error(
                    f"API error ({error.status_code}): {error.message}"
                )

    if not records:
        return

    # SELECT RECORD
    record_ids = [
        record[config["id"]]
        for record in records
    ]

    selected_id = st.selectbox(
        f"Select {create_label} to manage",
        record_ids,
        key=f"manage_{page}",
    )

    selected = next(
        record
        for record in records
        if record[config["id"]] == selected_id
    )

    # UPDATE
    with st.expander(f"Update selected {create_label}", expanded=False):

        update_coordinates = False

        has_coordinates = (
            selected.get("latitude") is not None
            and selected.get("longitude") is not None
        )

        # IMPORTANT: Checkbox is outside st.form.
        if page == "Shelters":
            update_coordinates = st.checkbox(
                "Set verified map coordinates",
                value=has_coordinates,
                key=f"update_{page}_{selected_id}_coordinates_enabled",
            )

        with st.form(f"update_{page.lower()}_form"):
            updates = {}

            for item in config["fields"]:
                field, label, kind, *extra = item

                updates[field] = _field_input(
                    field,
                    label,
                    kind,
                    existing=selected,
                    choices=extra[0] if extra else None,
                    key_prefix=f"update_{page}_{selected_id}",
                    coordinates_enabled=update_coordinates,
                )

            submitted = st.form_submit_button(
                "Save changes",
                type="primary",
            )

        if submitted:
            if page == "Shelters" and not _validate_coordinates(updates):
                return

            try:
                api.patch(
                    f"{config['path']}/{selected_id}",
                    updates,
                )

                st.success(f"{create_label} updated successfully.")
                st.rerun()

            except APIError as error:
                st.error(
                    f"API error ({error.status_code}): {error.message}"
                )

    # DELETE
    with st.expander(f"Delete selected {create_label}", expanded=False):
        st.warning("Deletion is permanent.")

        confirm = st.checkbox(
            "I understand and want to delete this record.",
            key=f"confirm_delete_{page}_{selected_id}",
        )

        if st.button(
            "Delete record",
            disabled=not confirm,
            key=f"delete_{page}_{selected_id}",
        ):
            try:
                api.delete(f"{config['path']}/{selected_id}")
                st.success(f"{create_label} deleted successfully.")
                st.rerun()

            except APIError as error:
                st.error(
                    f"API error ({error.status_code}): {error.message}"
                )
