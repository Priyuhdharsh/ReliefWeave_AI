"""Interactive Chennai incident map for the ReliefWeave command dashboard."""
from __future__ import annotations

import html
import streamlit as st
import folium
from streamlit.components.v1 import html as st_html

CHENNAI_CENTER = (13.0827, 80.2707)


def _valid_coordinates(record):
    try:
        lat = float(record.get("latitude"))
        lon = float(record.get("longitude"))
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    # Reject (0, 0), which is almost always an unfilled/default coordinate.
    if lat == 0 and lon == 0:
        return None
    return lat, lon


def _safe(value):
    return html.escape(str(value if value is not None else "—"))


def _popup(title, rows):
    body = "".join(
        f"<div style='margin:3px 0'><b>{_safe(label)}:</b> {_safe(value)}</div>"
        for label, value in rows
    )
    return folium.Popup(
        f"<div style='font-family:Arial,sans-serif;min-width:190px'>"
        f"<b>{_safe(title)}</b>{body}</div>",
        max_width=300,
    )


def _add_records(layer, records, *, name_key, id_key, color, icon, detail_fields,
                 color_getter=None):
    plotted = 0
    missing = 0
    for item in records or []:
        coords = _valid_coordinates(item)
        if not coords:
            missing += 1
            continue
        marker_color = color_getter(item) if color_getter else color
        title = item.get(name_key) or f"{id_key}: {item.get(id_key, 'N/A')}"
        rows = []
        for label, key in detail_fields:
            if key == "available_spaces":
                try:
                    value = max(0, int(item.get("capacity") or 0) - int(item.get("occupied_count") or 0))
                except (TypeError, ValueError):
                    value = "—"
            else:
                value = item.get(key)
            rows.append((label, value))
        rows.insert(0, ("Location", item.get("location")))
        folium.Marker(
            location=coords,
            tooltip=str(title),
            popup=_popup(title, rows),
            icon=folium.Icon(color=marker_color, icon=icon, prefix="fa"),
        ).add_to(layer)
        plotted += 1
    return plotted, missing


def render_chennai_map(*, incidents, resources, hospitals, shelters, height=430):
    """Render the interactive map in the existing right-hand dashboard column."""
    fmap = folium.Map(
        location=CHENNAI_CENTER,
        zoom_start=11,
        tiles="OpenStreetMap",
        control_scale=True,
        prefer_canvas=True,
    )

    incident_layer = folium.FeatureGroup(name="Incidents", show=True)
    resource_layer = folium.FeatureGroup(name="Resources", show=True)
    hospital_layer = folium.FeatureGroup(name="Hospitals", show=True)
    shelter_layer = folium.FeatureGroup(name="Shelters", show=True)

    severity_colors = {
        "CRITICAL": "red",
        "HIGH": "orange",
        "MEDIUM": "beige",
        "LOW": "green",
    }

    def incident_color(item):
        return severity_colors.get(str(item.get("severity", "MEDIUM")).upper(), "blue")

    def resource_color(item):
        category = str(item.get("category", "")).lower()
        if "medical" in category or "medicine" in category or "drug" in category:
            return "red"
        if "water" in category:
            return "blue"
        if "food" in category:
            return "orange"
        if "rescue" in category or "vehicle" in category or "ambulance" in category:
            return "purple"
        return "gray"

    def hospital_color(item):
        try:
            available = int(item.get("available_beds") or 0)
            total = int(item.get("total_beds") or 0)
        except (TypeError, ValueError):
            return "blue"
        if available <= 0:
            return "red"
        if total and available / total <= 0.2:
            return "orange"
        return "green"

    def shelter_color(item):
        status = str(item.get("status", "OPEN")).upper()
        try:
            capacity = int(item.get("capacity") or 0)
            occupied = int(item.get("occupied_count") or 0)
        except (TypeError, ValueError):
            return "blue"
        if status in ("CLOSED", "INACTIVE", "TEMPORARILY_CLOSED"):
            return "gray"
        if capacity > 0 and occupied >= capacity:
            return "red"
        if capacity > 0 and (capacity - occupied) / capacity <= 0.2:
            return "orange"
        return "green"

    counts = {}
    missing = {}
    counts["incidents"], missing["incidents"] = _add_records(
        incident_layer, incidents, name_key="title", id_key="incident_id",
        color="red", icon="exclamation-triangle",
        detail_fields=[("Severity", "severity"), ("Status", "status"),
                       ("People affected", "affected_people"),
                       ("Reported", "created_at")],
        color_getter=incident_color,
    )
    counts["resources"], missing["resources"] = _add_records(
        resource_layer, resources, name_key="resource_name", id_key="resource_id",
        color="blue", icon="box",
        detail_fields=[("Category", "category"), ("Available", "available_quantity"),
                       ("Total quantity", "quantity"), ("Status", "status")],
        color_getter=resource_color,
    )
    counts["hospitals"], missing["hospitals"] = _add_records(
        hospital_layer, hospitals, name_key="hospital_name", id_key="hospital_id",
        color="green", icon="plus-square",
        detail_fields=[("Available beds", "available_beds"),
                       ("Total beds", "total_beds"), ("Status", "status")],
        color_getter=hospital_color,
    )
    counts["shelters"], missing["shelters"] = _add_records(
        shelter_layer, shelters, name_key="shelter_name", id_key="shelter_id",
        color="green", icon="home",
        detail_fields=[("Capacity", "capacity"), ("Occupied", "occupied_count"),
                       ("Available spaces", "available_spaces"), ("Status", "status")],
        color_getter=shelter_color,
    )

    for layer in (incident_layer, resource_layer, hospital_layer, shelter_layer):
        layer.add_to(fmap)
    folium.LayerControl(collapsed=False).add_to(fmap)

    # Fit to verified locations when available; otherwise retain the Chennai view.
    all_points = []
    for records in (incidents, resources, hospitals, shelters):
        for item in records or []:
            coords = _valid_coordinates(item)
            if coords:
                all_points.append(coords)
    if len(all_points) == 1:
        fmap.location = all_points[0]
        fmap.zoom_start = 14
    elif len(all_points) > 1:
        fmap.fit_bounds(all_points, padding=(25, 25))

    st_html(fmap.get_root().render(), height=height, scrolling=False)

    total_plotted = sum(counts.values())
    total_missing = sum(missing.values())
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Incidents", counts["incidents"])
    c2.metric("Resources", counts["resources"])
    c3.metric("Hospitals", counts["hospitals"])
    c4.metric("Shelters", counts["shelters"])

    if total_plotted == 0:
        st.info(
            "Chennai base map is ready. No operational records have verified "
            "latitude/longitude yet, so no markers are plotted. Add verified "
            "coordinates to records to display them here."
        )
    elif total_missing:
        st.caption(
            f"{total_plotted} locations plotted. {total_missing} records hidden "
            "because their coordinates are missing or invalid."
        )
    else:
        st.caption(f"Showing {total_plotted} records with valid coordinates.")
