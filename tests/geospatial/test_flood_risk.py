import json

from frontend.components.flood_risk import classify_point, load_flood_zones


def test_missing_dataset_is_not_assessed(tmp_path):
    data, status = load_flood_zones(tmp_path / "missing.geojson")
    assert data is None
    assert "Not assessed" in status
    assert classify_point(13.08, 80.27, data) == "NOT_ASSESSED"


def test_valid_polygon_loads_and_classifies_points(tmp_path):
    path = tmp_path / "zones.geojson"
    payload = {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {"name": "Test zone", "risk_level": "HIGH"},
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[80.0, 13.0], [81.0, 13.0], [81.0, 14.0], [80.0, 14.0], [80.0, 13.0]]]
            }
        }]
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    data, status = load_flood_zones(path)
    assert data and len(data["features"]) == 1
    assert "Loaded 1" in status
    assert classify_point(13.5, 80.5, data) == "WITHIN_CONFIGURED_ZONE"
    assert classify_point(12.5, 79.5, data) == "OUTSIDE_CONFIGURED_ZONES"
