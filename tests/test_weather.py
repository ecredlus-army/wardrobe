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


def test_get_weather_for_range_uses_historical_when_end_date_beyond_15_days(monkeypatch):
    # start_date is within the 15-day forecast window but end_date is not -- Open-Meteo's
    # live forecast endpoint rejects requests whose end_date is beyond ~today+16 days, so
    # this must fall back to historical_average rather than picking forecast off start_date alone.
    monkeypatch.setattr(weather, "get_forecast", lambda *a, **k: [{"date": "should not be used"}])
    monkeypatch.setattr(weather, "get_historical_average", lambda *a, **k: [{"date": "typical"}])

    result = weather.get_weather_for_range(
        30.27, -97.74, date(2026, 8, 24), date(2026, 8, 31), today=date(2026, 8, 10)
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


def test_summarize_for_prompt_omits_precipitation_clause_when_none():
    text = weather.summarize_for_prompt(
        {
            "kind": "historical_average",
            "days": [{"date": "2026-12-01", "temp_max": 46.0, "temp_min": 42.0, "precipitation_probability": None}],
        }
    )

    assert text == "Typical (historical average) weather:\n- 2026-12-01: high 46°F, low 42°F"
    assert "precip" not in text.lower()


def test_get_historical_average_produces_none_precipitation_when_no_valid_samples(monkeypatch):
    # The archive API does not support precipitation_probability_max and returns null for it;
    # a bucket with only None precipitation samples must report None, never a fabricated 0.
    payload = {
        "daily": {
            "time": ["2026-12-01"],
            "temperature_2m_max": [46.0],
            "temperature_2m_min": [42.0],
            "precipitation_probability_max": [None],
        }
    }
    monkeypatch.setattr(weather.requests, "get", lambda url, params, timeout: FakeResponse(payload))

    days = weather.get_historical_average(30.27, -97.74, date(2026, 12, 1), date(2026, 12, 1), years_back=1)

    assert len(days) == 1
    assert days[0]["precipitation_probability"] is None
    assert days[0]["temp_max"] == 46.0
    assert days[0]["temp_min"] == 42.0


def test_get_historical_average_averages_precipitation_over_valid_samples_only(monkeypatch):
    # Two years back: one year has a real precipitation sample, the other has null.
    # The average must be computed over the single valid sample, not diluted by the null.
    responses = [
        {
            "daily": {
                "time": ["2025-12-01"],
                "temperature_2m_max": [50.0],
                "temperature_2m_min": [40.0],
                "precipitation_probability_max": [20],
            }
        },
        {
            "daily": {
                "time": ["2024-12-01"],
                "temperature_2m_max": [42.0],
                "temperature_2m_min": [38.0],
                "precipitation_probability_max": [None],
            }
        },
    ]
    calls = {"count": 0}

    def fake_get(url, params, timeout):
        response = FakeResponse(responses[calls["count"]])
        calls["count"] += 1
        return response

    monkeypatch.setattr(weather.requests, "get", fake_get)

    days = weather.get_historical_average(30.27, -97.74, date(2026, 12, 1), date(2026, 12, 1), years_back=2)

    assert len(days) == 1
    assert days[0]["precipitation_probability"] == 20
    assert days[0]["temp_max"] == 46.0
    assert days[0]["temp_min"] == 39.0
