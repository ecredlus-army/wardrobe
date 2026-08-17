from datetime import date

import pytest

from backend import weather


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


def test_geocode_returns_first_result(monkeypatch):
    def fake_get(url, params, timeout):
        assert "geocoding-api" in url
        return FakeResponse({"results": [{"name": "Austin", "latitude": 30.27, "longitude": -97.74}]})

    monkeypatch.setattr(weather.requests, "get", fake_get)

    result = weather.geocode("Austin")

    assert result == {"name": "Austin", "lat": 30.27, "lon": -97.74}


def test_geocode_raises_when_no_results(monkeypatch):
    monkeypatch.setattr(weather.requests, "get", lambda url, params, timeout: FakeResponse({"results": []}))

    with pytest.raises(weather.WeatherError):
        weather.geocode("Nowhereville")


def test_geocode_wraps_connection_failure_as_weather_error(monkeypatch):
    def raise_connection_error(url, params, timeout):
        raise weather.requests.RequestException("network unreachable")

    monkeypatch.setattr(weather.requests, "get", raise_connection_error)

    with pytest.raises(weather.WeatherError):
        weather.geocode("Austin")


def test_get_forecast_wraps_connection_failure_as_weather_error(monkeypatch):
    def raise_connection_error(url, params, timeout):
        raise weather.requests.RequestException("network unreachable")

    monkeypatch.setattr(weather.requests, "get", raise_connection_error)

    with pytest.raises(weather.WeatherError):
        weather.get_forecast(30.27, -97.74, date(2026, 8, 20), date(2026, 8, 21))


def test_get_forecast_zips_daily_arrays(monkeypatch):
    payload = {
        "daily": {
            "time": ["2026-08-20", "2026-08-21"],
            "temperature_2m_max": [95.0, 97.0],
            "temperature_2m_min": [75.0, 76.0],
            "precipitation_probability_max": [10, 40],
        }
    }
    monkeypatch.setattr(weather.requests, "get", lambda url, params, timeout: FakeResponse(payload))

    days = weather.get_forecast(30.27, -97.74, date(2026, 8, 20), date(2026, 8, 21))

    assert days == [
        {"date": "2026-08-20", "temp_max": 95.0, "temp_min": 75.0, "precipitation_probability": 10},
        {"date": "2026-08-21", "temp_max": 97.0, "temp_min": 76.0, "precipitation_probability": 40},
    ]


def test_get_weather_for_range_uses_forecast_within_15_days(monkeypatch):
    monkeypatch.setattr(weather, "get_forecast", lambda *a, **k: [{"date": "x"}])
    monkeypatch.setattr(weather, "get_historical_average", lambda *a, **k: [{"date": "should not be used"}])

    result = weather.get_weather_for_range(
        30.27, -97.74, date(2026, 8, 20), date(2026, 8, 21), today=date(2026, 8, 10)
    )

    assert result == {"kind": "forecast", "days": [{"date": "x"}]}


def test_get_weather_for_range_uses_historical_beyond_15_days(monkeypatch):
    monkeypatch.setattr(weather, "get_forecast", lambda *a, **k: [{"date": "should not be used"}])
    monkeypatch.setattr(weather, "get_historical_average", lambda *a, **k: [{"date": "typical"}])

    result = weather.get_weather_for_range(
        30.27, -97.74, date(2026, 12, 1), date(2026, 12, 2), today=date(2026, 8, 10)
    )

    assert result == {"kind": "historical_average", "days": [{"date": "typical"}]}


def test_summarize_for_prompt_labels_forecast_vs_historical():
    forecast_text = weather.summarize_for_prompt(
        {"kind": "forecast", "days": [{"date": "2026-08-20", "temp_max": 95.0, "temp_min": 75.0, "precipitation_probability": 10}]}
    )
    historical_text = weather.summarize_for_prompt({"kind": "historical_average", "days": []})

    assert "Forecast" in forecast_text
    assert "95" in forecast_text
    assert "Typical" in historical_text
