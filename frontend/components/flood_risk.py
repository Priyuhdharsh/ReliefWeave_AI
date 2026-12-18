"""Load and validate authoritative flood-zone GeoJSON for map visualization.

No flood zones are bundled: operators must supply a verified GeoJSON source.
Missing or invalid data is reported as Not assessed, never as low/no risk.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import geopandas as gpd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_GEOJSON = PROJECT_ROOT / "data" / "geospatial" / "flood_zones.geojson"


def load_flood_zones(path: str | Path | None = None) -> tuple[dict[str, Any] | None, str]:
    """Return a validated GeoJSON FeatureCollection and a provenance status."""
    source = Path(path) if path else DEFAULT_GEOJSON
    if not source.is_file():
        return None, "Not assessed — no verified flood-zone GeoJSON configured."
    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
        if raw.get("type") != "FeatureCollection" or not isinstance(raw.get("features"), list):
            return None, "Not assessed — GeoJSON must be a FeatureCollection."
        frame = gpd.read_file(source)
        if frame.empty:
            return None, "Not assessed — flood-zone dataset contains no features."
        if frame.crs is None:
            return None, "Not assessed — dataset CRS is missing."
        if frame.crs.to_epsg() != 4326:
            frame = frame.to_crs(epsg=4326)
        if not frame.geometry.geom_type.isin(["Polygon", "MultiPolygon"]).all():
            return None, "Not assessed — flood zones must be Polygon or MultiPolygon features."
        if not frame.geometry.is_valid.all():
            return None, "Not assessed — dataset contains invalid geometries."
        features = json.loads(frame.to_json()).get("features", [])
        if not features:
            return None, "Not assessed — no usable flood-zone polygons found."
        return {"type": "FeatureCollection", "features": features}, f"Loaded {len(features)} verified polygon feature(s) from {source.name}; review source metadata before operational use."
    except (OSError, ValueError, TypeError, json.JSONDecodeError, Exception) as exc:
        # Keep the dashboard available if an optional GIS dataset is malformed.
        return None, f"Not assessed — could not load flood-zone dataset ({type(exc).__name__})."


def classify_point(latitude: float, longitude: float, geojson: dict[str, Any] | None) -> str:
    """Spatially test a WGS84 point against configured polygons using GeoPandas."""
    if not geojson:
        return "NOT_ASSESSED"
    try:
        zones = gpd.GeoDataFrame.from_features(geojson["features"], crs="EPSG:4326")
        point = gpd.GeoSeries.from_xy([longitude], [latitude], crs="EPSG:4326").iloc[0]
        return "WITHIN_CONFIGURED_ZONE" if zones.geometry.covers(point).any() else "OUTSIDE_CONFIGURED_ZONES"
    except Exception:
        return "NOT_ASSESSED"
