import json

from fastapi.testclient import TestClient

from backend.main import create_app


def _make_app(tmp_path):
    (tmp_path / "images").mkdir()
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / "index.html").write_text("<html></html>")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "wardrobe.json").write_text(json.dumps([]))
    return create_app(tmp_path)


def test_select_then_history_round_trips(tmp_path):
    client = TestClient(_make_app(tmp_path))

    select_response = client.post(
        "/api/select",
        json={
            "scenario": "dinner out",
            "qna": [],
            "weather": None,
            "options": [{"id": 1, "items": [1], "generic_items": [], "rationale": "r", "weather_fit": None, "occasion_fit": "o"}],
            "selected_option_id": 1,
        },
    )

    assert select_response.status_code == 200
    assert select_response.json() == {"ok": True}

    history_response = client.get("/api/history")
    entries = history_response.json()
    assert len(entries) == 1
    assert entries[0]["scenario"] == "dinner out"
    assert "timestamp" in entries[0]


def test_history_returns_most_recent_first(tmp_path):
    client = TestClient(_make_app(tmp_path))
    for scenario in ["first", "second"]:
        client.post(
            "/api/select",
            json={"scenario": scenario, "qna": [], "weather": None, "options": [], "selected_option_id": None},
        )

    entries = client.get("/api/history").json()

    assert [entry["scenario"] for entry in entries] == ["second", "first"]
