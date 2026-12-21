from unittest.mock import patch

from src.services import weather_service as ws
from src.services.multimodal_context import format_media_block, live_items, media_to_evidence_items, uploads

FORECAST = {
    "current": {"temperature_2m": 27.4, "relative_humidity_2m": 81, "wind_speed_10m": 14, "precipitation": 0.2, "weather_code": 61},
    "daily": {"time": ["2026-12-21", "2026-12-22"], "weather_code": [63, 3], "temperature_2m_max": [29, 30],
              "temperature_2m_min": [24, 25], "precipitation_sum": [12.4, 0], "precipitation_probability_max": [80, 10],
              "wind_speed_10m_max": [25, 18]},
}
PLACE = {"name": "Chennai", "admin1": "Tamil Nadu", "country": "India", "latitude": 13.08, "longitude": 80.27}


def test_detects_weather_goals_and_places():
    assert ws.is_weather_goal("What is the Weather prediction from IMD ?")
    assert not ws.is_weather_goal("Which hospitals have beds?")
    assert ws.is_weather_only("weather forecast for Chennai")
    assert not ws.is_weather_only("Will rain worsen the flooding in T. Nagar?")
    goal = ("What is the weather from IMD?\n\nClarifying question: For which specific location do you want it?\n"
            "User's answer: What is the weather prediction from IMD for Chennai ?")
    assert ws.extract_place(goal) == "Chennai"
    assert ws.extract_place("what is the weather") is None


def test_evidence_is_labelled_as_live_not_imd():
    with patch.object(ws, "_geocode", return_value=PLACE), patch.object(ws, "_fetch_forecast", return_value=FORECAST):
        items = ws.live_weather_evidence("weather forecast for Chennai")
    assert len(items) == 1 and items[0]["origin"] == "live"
    text = items[0]["content"]
    assert "NOT an official IMD bulletin" in text and "2026-12-21" in text and "Rain" in text
    assert live_items(items) == items and uploads(items) == []
    shaped = media_to_evidence_items(items)[0]
    assert shaped["source"].startswith("Live data:") and "not an official IMD" in shaped["content"]
    assert "Live data:" in format_media_block(items)


def test_unknown_place_falls_back_to_chennai_with_a_note():
    with patch.object(ws, "_geocode", return_value=None), patch.object(ws, "_fetch_forecast", return_value=FORECAST):
        items = ws.live_weather_evidence("weather in Zzyzx")
    assert "could not be located" in items[0]["content"] and "Chennai" in items[0]["content"]


def test_never_raises_and_ignores_other_goals():
    assert ws.live_weather_evidence("Which hospitals have beds?") == []
    with patch.object(ws, "_fetch_forecast", side_effect=RuntimeError("down")):
        assert ws.live_weather_evidence("weather forecast for Chennai") == []


def test_severe_weather_alert_is_added_only_when_thresholds_are_crossed():
    assert ws.severe_conditions(FORECAST) == []
    assert "SEVERE WEATHER ALERT" not in ws.format_forecast(PLACE, FORECAST)

    severe = {**FORECAST, "daily": {**FORECAST["daily"], "precipitation_sum": [80.0, 0],
                                    "wind_speed_10m_max": [25, 55], "weather_code": [65, 95]}}
    findings = ws.severe_conditions(severe)
    assert any("heavy rainfall" in f and "2026-12-21" in f for f in findings)
    assert any("strong wind" in f and "2026-12-22" in f for f in findings)
    assert any("thunderstorm" in f for f in findings)
    text = ws.format_forecast(PLACE, severe)
    assert "SEVERE WEATHER ALERT" in text and "not an official warning" in text


def test_precautions_rule_is_in_the_agent_prompt():
    from pathlib import Path
    source = Path(ws.__file__).parents[1].joinpath("workflows", "supervisor_worker.py").read_text()
    assert "SEVERE WEATHER ALERT" in source and "Precautions and preparedness" in source
