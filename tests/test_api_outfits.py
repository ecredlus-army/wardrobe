import json
from datetime import date

from fastapi.testclient import TestClient

from backend import claude_client, weather
from backend.main import create_app


def _make_app(tmp_path, settings=None):
    (tmp_path / "images").mkdir()
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / "index.html").write_text("<html></html>")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "wardrobe.json").write_text(json.dumps([{"id": 1, "category": "Blazer"}]))
    if settings is not None:
        (tmp_path / "data" / "settings.json").write_text(json.dumps(settings))
    return create_app(tmp_path)


def test_post_questions_returns_claude_result(tmp_path, monkeypatch):
    monkeypatch.setattr(
        claude_client,
        "ask_questions",
        lambda scenario, items, history: {
            "needs_weather": True,
            "location_prompt": "Where are you headed?",
            "date_prompt": "What dates?",
            "questions": ["Business casual or formal?"],
        },
    )
    client = TestClient(_make_app(tmp_path))

    response = client.post("/api/questions", json={"scenario": "conference trip"})

    assert response.status_code == 200
    body = response.json()
    assert body["needs_weather"] is True
    assert body["questions"] == ["Business casual or formal?"]


def test_post_questions_returns_502_on_claude_failure(tmp_path, monkeypatch):
    def raise_error(scenario, items, history):
        raise claude_client.ClaudeCLIError("boom")

    monkeypatch.setattr(claude_client, "ask_questions", raise_error)
    client = TestClient(_make_app(tmp_path))

    response = client.post("/api/questions", json={"scenario": "conference trip"})

    assert response.status_code == 502


def _three_options(prefix="r", packing_list=None):
    return {
        "options": [
            {"id": 1, "items": [1, 2], "generic_items": [], "rationale": f"{prefix}1", "weather_fit": None, "occasion_fit": "o1"},
            {"id": 2, "items": [1, 2], "generic_items": [], "rationale": f"{prefix}2", "weather_fit": None, "occasion_fit": "o2"},
            {"id": 3, "items": [1, 2], "generic_items": [], "rationale": f"{prefix}3", "weather_fit": None, "occasion_fit": "o3"},
        ],
        "packing_list": packing_list or {"day_plan": [], "extras": []},
    }


def test_post_outfits_resolves_weather_from_location_when_trip_like(tmp_path, monkeypatch):
    monkeypatch.setattr(weather, "geocode", lambda location: {"name": "Austin", "lat": 30.27, "lon": -97.74})
    monkeypatch.setattr(
        weather, "get_weather_for_range", lambda lat, lon, start, end, today: {"kind": "forecast", "days": []}
    )
    captured = {}
    day_plan_packing = {
        "day_plan": [{"day": "Day 1", "items": [1, 2], "generic_items": []}],
        "extras": ["Toothbrush", "Phone charger"],
    }

    def fake_ask_outfits(scenario, qna, weather_payload, items, history, is_trip_like=False, trip_start=None, trip_end=None):
        captured["weather_payload"] = weather_payload
        captured["is_trip_like"] = is_trip_like
        captured["trip_start"] = trip_start
        captured["trip_end"] = trip_end
        return _three_options(packing_list=day_plan_packing)

    monkeypatch.setattr(claude_client, "ask_outfits", fake_ask_outfits)
    client = TestClient(_make_app(tmp_path))

    response = client.post(
        "/api/outfits",
        json={
            "scenario": "conference trip",
            "qna": [{"question": "Business casual or formal?", "answer": "Business casual"}],
            "needs_weather": True,
            "location": "Austin",
            "date_start": "2026-08-20",
            "date_end": "2026-08-22",
        },
    )

    assert response.status_code == 200
    assert response.json()["weather"] == {"kind": "forecast", "days": []}
    assert len(response.json()["options"]) == 3
    assert response.json()["packing_list"] == day_plan_packing
    assert captured["weather_payload"] == {"kind": "forecast", "days": []}
    assert captured["is_trip_like"] is True
    assert captured["trip_start"] == "2026-08-20"
    assert captured["trip_end"] == "2026-08-22"


def test_post_outfits_degrades_to_error_payload_when_geocode_fails_for_trip(tmp_path, monkeypatch):
    def raise_geocode_error(location):
        raise weather.WeatherError("some message")

    monkeypatch.setattr(weather, "geocode", raise_geocode_error)
    captured = {}

    def fake_ask_outfits(scenario, qna, weather_payload, items, history, is_trip_like=False, trip_start=None, trip_end=None):
        captured["weather_payload"] = weather_payload
        return _three_options()

    monkeypatch.setattr(claude_client, "ask_outfits", fake_ask_outfits)
    client = TestClient(_make_app(tmp_path))

    response = client.post(
        "/api/outfits",
        json={
            "scenario": "conference trip",
            "needs_weather": True,
            "location": "Nowhereville",
            "date_start": "2026-08-20",
            "date_end": "2026-08-22",
        },
    )

    assert response.status_code == 200
    assert response.json()["weather"] == {"error": "some message"}
    # The frontend still needs to see the error payload, but Claude must never be told
    # this truthy {"error": ...} dict is real weather data.
    assert captured["weather_payload"] is None


def test_post_outfits_uses_saved_home_location_when_not_trip_like(tmp_path, monkeypatch):
    monkeypatch.setattr(
        weather, "get_weather_for_range", lambda lat, lon, start, end, today: {"kind": "forecast", "days": []}
    )
    monkeypatch.setattr(claude_client, "ask_outfits", lambda *a, **k: _three_options())
    client = TestClient(_make_app(tmp_path, settings={"home_location": "Austin", "lat": 30.27, "lon": -97.74}))

    response = client.post("/api/outfits", json={"scenario": "casual Tuesday", "needs_weather": False})

    assert response.status_code == 200
    assert response.json()["weather"] == {"kind": "forecast", "days": []}
    assert len(response.json()["options"]) == 3


def test_post_outfits_skips_weather_when_no_home_location_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(claude_client, "ask_outfits", lambda *a, **k: _three_options())
    client = TestClient(_make_app(tmp_path))

    response = client.post("/api/outfits", json={"scenario": "casual Tuesday", "needs_weather": False})

    assert response.status_code == 200
    assert response.json()["weather"] is None
    assert len(response.json()["options"]) == 3


def test_post_outfits_returns_502_when_claude_returns_wrong_option_count(tmp_path, monkeypatch):
    monkeypatch.setattr(
        claude_client,
        "ask_outfits",
        lambda *a, **k: {
            "options": [
                {"id": 1, "items": [1], "generic_items": [], "rationale": "r1", "weather_fit": None, "occasion_fit": "o1"},
            ]
        },
    )
    client = TestClient(_make_app(tmp_path))

    response = client.post("/api/outfits", json={"scenario": "casual Tuesday", "needs_weather": False})

    assert response.status_code == 502
    assert "3 outfit options" in response.json()["detail"]


def test_post_outfits_returns_502_when_claude_returns_empty_options(tmp_path, monkeypatch):
    monkeypatch.setattr(claude_client, "ask_outfits", lambda *a, **k: {"options": []})
    client = TestClient(_make_app(tmp_path))

    response = client.post("/api/outfits", json={"scenario": "casual Tuesday", "needs_weather": False})

    assert response.status_code == 502
    assert "3 outfit options" in response.json()["detail"]
