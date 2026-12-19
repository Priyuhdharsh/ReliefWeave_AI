"""Interactive Chennai emergency map with severity-based incident markers."""
from __future__ import annotations

import html
import streamlit as st
import folium
from streamlit.components.v1 import html as st_html

CHENNAI_CENTER = (13.0827, 80.2707)

# CSS colors are used for incidents so Medium can be clearly yellow.
INCIDENT_SEVERITY_COLORS = {
    "CRITICAL": "#dc2626",  # red
    "HIGH": "#f97316",      # orange
    "MEDIUM": "#eab308",    # yellow
    "LOW": "#22c55e",       # green
}


def _valid_coordinates(record):
    try:
        lat = float(record.get("latitude"))
        lon = float(record.get("longitude"))
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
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
        max_width=320,
    )


def _add_incident_marker(layer, item):
    coords = _valid_coordinates(item)
    if not coords:
        return False

    severity = str(item.get("severity", "MEDIUM")).upper()
    color = INCIDENT_SEVERITY_COLORS.get(severity, "#64748b")
    title = item.get("title") or f"Incident {item.get('incident_id', 'N/A')}"

    rows = [
        ("Location", item.get("location")),
        ("Severity", severity),
        ("Status", item.get("status")),
        ("People affected", item.get("affected_people")),
        ("Description", item.get("description")),
        ("Reported", item.get("created_at")),
    ]

    icon = folium.DivIcon(
        html=(
            "<div style='"
            f"background:{color};"
            "width:28px;height:28px;border:2px solid white;"
            "border-radius:50%;display:flex;align-items:center;"
            "justify-content:center;color:white;font-weight:700;"
            "font-size:16px;box-shadow:0 1px 5px rgba(0,0,0,.55);"
            "transform:translate(-2px,-2px)'>!</div>"
        ),
        icon_size=(30, 30),
        icon_anchor=(15, 15),
    )

    folium.Marker(
        location=coords,
        tooltip=f"{severity}: {title}",
        popup=_popup(title, rows),
        icon=icon,
    ).add_to(layer)
    return True


def _add_records(
    layer, records, *, name_key, id_key, color, icon, detail_fields,
    color_getter=None,
):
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
                    value = max(
                        0,
                        int(item.get("capacity") or 0)
                        - int(item.get("occupied_count") or 0),
                    )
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


def render_chennai_map(*, incidents, resources, hospitals, shelters, weather=None, flood_zones=None, agent_entities=None, height=430):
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
    weather_layer = folium.FeatureGroup(name="Live weather", show=bool(weather))

    incident_count = 0
    incident_missing = 0
    for incident in incidents or []:
        if _add_incident_marker(incident_layer, incident):
            incident_count += 1
        else:
            incident_missing += 1

    def resource_color(item):
        category = str(item.get("category", "")).lower()
        if any(word in category for word in ("medical", "medicine", "drug")):
            return "red"
        if "water" in category:
            return "blue"
        if "food" in category:
            return "orange"
        if any(word in category for word in ("rescue", "vehicle", "ambulance")):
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

    resource_count, resource_missing = _add_records(
        resource_layer,
        resources,
        name_key="resource_name",
        id_key="resource_id",
        color="blue",
        icon="box",
        detail_fields=[
            ("Category", "category"),
            ("Available", "available_quantity"),
            ("Total quantity", "quantity"),
            ("Status", "status"),
        ],
        color_getter=resource_color,
    )

    hospital_count, hospital_missing = _add_records(
        hospital_layer,
        hospitals,
        name_key="hospital_name",
        id_key="hospital_id",
        color="green",
        icon="plus-square",
        detail_fields=[
            ("Available beds", "available_beds"),
            ("Total beds", "total_beds"),
            ("Status", "status"),
        ],
        color_getter=hospital_color,
    )

    shelter_count, shelter_missing = _add_records(
        shelter_layer,
        shelters,
        name_key="shelter_name",
        id_key="shelter_id",
        color="green",
        icon="home",
        detail_fields=[
            ("Capacity", "capacity"),
            ("Occupied", "occupied_count"),
            ("Available spaces", "available_spaces"),
            ("Status", "status"),
        ],
        color_getter=shelter_color,
    )

    # Agent context is sourced from the latest successful /emergency/coordinate
    # response. It is a database snapshot, not a claim that every record was
    # individually recommended by the agent.
    agent_layer = folium.FeatureGroup(
        name="Agent context",
        show=bool(agent_entities),
    )
    agent_count = 0
    agent_missing = 0
    agent_priority_colors = {
        "CRITICAL": "#dc2626",
        "HIGH": "#f97316",
        "MEDIUM": "#eab308",
        "LOW": "#22c55e",
    }
    for entity in agent_entities or []:
        coords = _valid_coordinates(entity)
        if not coords:
            agent_missing += 1
            continue

        entity_type = str(entity.get("entity_type", "record")).replace("_", " ").title()
        priority = str(entity.get("priority", "LOW")).upper()
        color = agent_priority_colors.get(priority, "#8b5cf6")
        title = entity.get("name") or f"{entity_type} {entity.get('entity_id', '')}"
        rows = [
            ("Entity type", entity_type),
            ("Database ID", entity.get("entity_id")),
            ("Status", entity.get("status")),
            ("Priority", priority),
            ("Evidence source", entity.get("evidence_source")),
        ]
        folium.CircleMarker(
            location=coords,
            radius=11,
            color="#ffffff",
            weight=2,
            fill=True,
            fill_color=color,
            fill_opacity=0.95,
            tooltip=f"Agent context · {entity_type}: {title}",
            popup=_popup(title, rows),
        ).add_to(agent_layer)
        agent_count += 1

    if agent_entities:
        agent_layer.add_to(fmap)

    if weather:
        weather_popup = _popup("Chennai live weather", [
            ("Condition", weather.get("condition")),
            ("Temperature", f"{weather.get('temperature_c')} °C"),
            ("Humidity", f"{weather.get('humidity_pct')}%"),
            ("Precipitation", f"{weather.get('precipitation_mm')} mm"),
            ("Wind", f"{weather.get('wind_kmh')} km/h"),
            ("Observed", weather.get("observed_at")),
            ("Source", weather.get("source")),
            ("Flood risk", "Not assessed from weather alone"),
        ])
        folium.Marker(
            location=CHENNAI_CENTER,
            tooltip="Chennai live weather",
            popup=weather_popup,
            icon=folium.Icon(color="cadetblue", icon="cloud", prefix="fa"),
        ).add_to(weather_layer)

    if flood_zones and flood_zones.get("features"):
        def flood_style(_feature):
            return {
                "color": "#38bdf8",
                "weight": 2,
                "fillColor": "#0ea5e9",
                "fillOpacity": 0.22,
            }
        folium.GeoJson(
            flood_zones,
            name="Configured flood zones",
            style_function=flood_style,
            tooltip=folium.GeoJsonTooltip(
                fields=[key for key in ("name", "zone_name", "risk_level", "source")
                        if key in (flood_zones["features"][0].get("properties") or {})],
                aliases=["Name", "Zone", "Risk level", "Source"][:len([key for key in ("name", "zone_name", "risk_level", "source") if key in (flood_zones["features"][0].get("properties") or {})])],
                localize=True,
            ) if any(key in (flood_zones["features"][0].get("properties") or {}) for key in ("name", "zone_name", "risk_level", "source")) else None,
        ).add_to(fmap)

    for layer in (
        incident_layer,
        resource_layer,
        hospital_layer,
        shelter_layer,
        weather_layer,
    ):
        layer.add_to(fmap)

    folium.LayerControl(collapsed=False).add_to(fmap)

    all_points = []
    for records in (incidents, resources, hospitals, shelters, agent_entities):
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

    counts = {
        "Incidents": incident_count,
        "Resources": resource_count,
        "Hospitals": hospital_count,
        "Shelters": shelter_count,
    }
    missing = (
        incident_missing
        + resource_missing
        + hospital_missing
        + shelter_missing
    )

    cols = st.columns(4)
    for col, (label, count) in zip(cols, counts.items()):
        col.metric(label, count)

    total_plotted = sum(counts.values())
    if agent_entities:
        st.caption(
            f"Agent context overlay: {agent_count} database-backed records plotted"
            + (f"; {agent_missing} hidden due to missing/invalid coordinates." if agent_missing else ".")
        )
    if total_plotted == 0 and not agent_count:
        st.info(
            "Chennai base map is ready. No operational or agent-context records "
            "have verified latitude/longitude, so no markers are plotted."
        )
    elif total_plotted:
        if missing:
            st.caption(
                f"{total_plotted} operational locations plotted. {missing} records hidden "
                "because their coordinates are missing or invalid."
            )
        else:
            st.caption(
                f"Showing {total_plotted} operational records with valid coordinates."
            )
