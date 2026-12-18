# Flood-zone GeoJSON input

Place an authoritative, reviewed GeoJSON FeatureCollection at `flood_zones.geojson`.

Requirements:
- Polygon or MultiPolygon features.
- A declared CRS; the loader converts it to WGS84 (EPSG:4326).
- Keep source name, source URL, publication/update date, and risk classification in feature properties or an accompanying provenance note.
- Do not use hand-drawn/sample polygons for live operational decisions.

No flood polygons are bundled because no verified Chennai flood-zone dataset was supplied for this project. Until one is configured, the app reports `Not assessed` and does not infer safety from the absence of polygons.
