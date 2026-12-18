"""Failure-path tests for the live Open-Meteo weather integration."""

from unittest.mock import Mock

import pytest
import requests

from frontend.components import weather_service


@pytest.fixture(autouse=True)
def clear_weather_cache():
    """Keep Streamlit's cached result from leaking between tests."""
    weather_service.get_chennai_weather.clear()
    yield
    weather_service.get_chennai_weather.clear()


def test_weather_timeout_returns_safe_runtime_error(monkeypatch):
    def fake_get(*args, **kwargs):
        raise requests.Timeout("request timed out")

    monkeypatch.setattr(weather_service.requests, "get", fake_get)

    with pytest.raises(RuntimeError, match="Live weather is temporarily unavailable"):
        weather_service.get_chennai_weather()


def test_weather_connection_error_returns_safe_runtime_error(monkeypatch):
    def fake_get(*args, **kwargs):
        raise requests.ConnectionError("network unavailable")

    monkeypatch.setattr(weather_service.requests, "get", fake_get)

    with pytest.raises(RuntimeError, match="Live weather is temporarily unavailable"):
        weather_service.get_chennai_weather()


def test_weather_http_error_returns_safe_runtime_error(monkeypatch):
    response = Mock()
    response.raise_for_status.side_effect = requests.HTTPError("503 Service Unavailable")
    monkeypatch.setattr(weather_service.requests, "get", lambda *args, **kwargs: response)

    with pytest.raises(RuntimeError, match="Live weather is temporarily unavailable"):
        weather_service.get_chennai_weather()


def test_invalid_json_returns_safe_runtime_error(monkeypatch):
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.side_effect = ValueError("invalid JSON")
    monkeypatch.setattr(weather_service.requests, "get", lambda *args, **kwargs: response)

    with pytest.raises(RuntimeError, match="Live weather is temporarily unavailable"):
        weather_service.get_chennai_weather()


def test_incomplete_weather_payload_returns_safe_runtime_error(monkeypatch):
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {"current": {"temperature_2m": 28.0}}
    monkeypatch.setattr(weather_service.requests, "get", lambda *args, **kwargs: response)

    with pytest.raises(RuntimeError, match="Live weather is temporarily unavailable"):
        weather_service.get_chennai_weather()
