"""Live Chennai weather from Open-Meteo. Weather is not a flood-risk verdict."""
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
import streamlit as st

WEATHER_API_URL = "https://api.open-meteo.com/v1/forecast"
CHENNAI_LATITUDE = 13.0827
CHENNAI_LONGITUDE = 80.2707
CHENNAI_TIMEZONE = "Asia/Kolkata"

WEATHER_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Depositing rime fog", 51: "Light drizzle",
    53: "Moderate drizzle", 55: "Dense drizzle", 56: "Freezing drizzle",
    57: "Dense freezing drizzle", 61: "Slight rain", 63: "Moderate rain",
    65: "Heavy rain", 66: "Freezing rain", 67: "Heavy freezing rain",
    71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow",
    77: "Snow grains", 80: "Rain showers", 81: "Moderate rain showers",
    82: "Violent rain showers", 85: "Snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with heavy hail",
}


@st.cache_data(ttl=900, show_spinner=False)
def get_chennai_weather():
    """Return normalized live weather, or raise a concise, safe error."""
    params = {
        "latitude": CHENNAI_LATITUDE,
        "longitude": CHENNAI_LONGITUDE,
        "current": "temperature_2m,relative_humidity_2m,precipitation,rain,weather_code,wind_speed_10m",
        "timezone": CHENNAI_TIMEZONE,
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
    }
    try:
        response = requests.get(WEATHER_API_URL, params=params, timeout=8)
        response.raise_for_status()
        payload = response.json()
        current = payload.get("current") or {}
        required = ("temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m", "weather_code", "time")
        if any(current.get(key) is None for key in required):
            raise ValueError("Weather provider returned incomplete current conditions.")
        code = int(current["weather_code"])
        return {
            "temperature_c": float(current["temperature_2m"]),
            "humidity_pct": int(current["relative_humidity_2m"]),
            "precipitation_mm": float(current["precipitation"]),
            "rain_mm": float(current.get("rain") or 0),
            "wind_kmh": float(current["wind_speed_10m"]),
            "weather_code": code,
            "condition": WEATHER_CODES.get(code, "Weather conditions unavailable"),
            "observed_at": str(current["time"]),
            "timezone": payload.get("timezone", CHENNAI_TIMEZONE),
            "source": "Open-Meteo",
            "fetched_at": datetime.now(ZoneInfo(CHENNAI_TIMEZONE)).isoformat(timespec="minutes"),
            # Weather alone cannot establish flood risk.
            "flood_risk_status": "Not assessed",
        }
    except (requests.RequestException, ValueError, TypeError, KeyError) as exc:
        raise RuntimeError("Live weather is temporarily unavailable. Please retry shortly.") from exc
