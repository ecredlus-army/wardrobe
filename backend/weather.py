from collections import defaultdict
from datetime import date, timedelta

import requests

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
DAILY_FIELDS = "temperature_2m_max,temperature_2m_min,precipitation_probability_max"


class WeatherError(Exception):
    pass


def geocode(location: str) -> dict:
    try:
        response = requests.get(GEOCODE_URL, params={"name": location, "count": 1}, timeout=10)
        response.raise_for_status()
    except requests.RequestException as error:
        raise WeatherError(f"Could not reach the weather service: {error}") from error
    results = response.json().get("results") or []
    if not results:
        raise WeatherError(f"Could not find a location matching '{location}'")
    top = results[0]
    return {"name": top["name"], "lat": top["latitude"], "lon": top["longitude"]}


def _zip_daily(daily: dict) -> list[dict]:
    dates = daily.get("time", [])
    highs = daily.get("temperature_2m_max", [])
    lows = daily.get("temperature_2m_min", [])
    precip = daily.get("precipitation_probability_max", [])
    return [
        {"date": d, "temp_max": h, "temp_min": l, "precipitation_probability": p}
        for d, h, l, p in zip(dates, highs, lows, precip)
    ]


def get_forecast(lat: float, lon: float, start_date: date, end_date: date) -> list[dict]:
    try:
        response = requests.get(
            FORECAST_URL,
            params={
                "latitude": lat,
                "longitude": lon,
                "daily": DAILY_FIELDS,
                "temperature_unit": "fahrenheit",
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "timezone": "auto",
            },
            timeout=10,
        )
        response.raise_for_status()
    except requests.RequestException as error:
        raise WeatherError(f"Could not reach the weather service: {error}") from error
    return _zip_daily(response.json().get("daily") or {})


def get_historical_average(lat: float, lon: float, start_date: date, end_date: date, years_back: int = 5) -> list[dict]:
    sums: dict[str, dict] = defaultdict(
        lambda: {"temp_max": 0.0, "temp_min": 0.0, "precipitation_probability": 0.0, "n": 0, "precip_n": 0}
    )

    for years in range(1, years_back + 1):
        try:
            past_start = start_date.replace(year=start_date.year - years)
            past_end = end_date.replace(year=end_date.year - years)
        except ValueError:
            continue  # Feb 29 requested in a year with no leap day; skip that year

        try:
            response = requests.get(
                ARCHIVE_URL,
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "daily": DAILY_FIELDS,
                    "temperature_unit": "fahrenheit",
                    "start_date": past_start.isoformat(),
                    "end_date": past_end.isoformat(),
                    "timezone": "auto",
                },
                timeout=10,
            )
            response.raise_for_status()
        except requests.RequestException as error:
            raise WeatherError(f"Could not reach the weather service: {error}") from error

        for offset, day in enumerate(_zip_daily(response.json().get("daily") or {})):
            bucket_date = (start_date + timedelta(days=offset)).isoformat()
            bucket = sums[bucket_date]
            bucket["temp_max"] += day["temp_max"] or 0
            bucket["temp_min"] += day["temp_min"] or 0
            if day["precipitation_probability"] is not None:
                bucket["precipitation_probability"] += day["precipitation_probability"]
                bucket["precip_n"] += 1
            bucket["n"] += 1

    return [
        {
            "date": bucket_date,
            "temp_max": bucket["temp_max"] / bucket["n"],
            "temp_min": bucket["temp_min"] / bucket["n"],
            "precipitation_probability": (
                round(bucket["precipitation_probability"] / bucket["precip_n"]) if bucket["precip_n"] > 0 else None
            ),
        }
        for bucket_date, bucket in sorted(sums.items())
        if bucket["n"] > 0
    ]


def get_weather_for_range(lat: float, lon: float, start_date: date, end_date: date, today: date) -> dict:
    if (start_date - today).days <= 15 and (end_date - today).days <= 15:
        return {"kind": "forecast", "days": get_forecast(lat, lon, start_date, end_date)}
    return {"kind": "historical_average", "days": get_historical_average(lat, lon, start_date, end_date)}


def summarize_for_prompt(weather: dict) -> str:
    label = "Forecast" if weather.get("kind") == "forecast" else "Typical (historical average)"
    lines = [f"{label} weather:"]
    for day in weather.get("days", []):
        line = f"- {day['date']}: high {day['temp_max']:.0f}°F, low {day['temp_min']:.0f}°F"
        if day.get("precipitation_probability") is not None:
            line += f", {day['precipitation_probability']}% chance of precipitation"
        lines.append(line)
    return "\n".join(lines)
