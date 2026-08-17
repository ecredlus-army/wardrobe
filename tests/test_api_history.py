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
    body = select_response.json()
    assert body["ok"] is True
    assert body["entry"]["scenario"] == "dinner out"
    assert body["entry"]["favorite"] is False
    assert "id" in body["entry"]

    history_response = client.get("/api/history")
    entries = history_response.json()
    assert len(entries) == 1
    assert entries[0]["scenario"] == "dinner out"
    assert "timestamp" in entries[0]
    assert entries[0]["id"] == body["entry"]["id"]


def test_history_returns_most_recent_first(tmp_path):
    client = TestClient(_make_app(tmp_path))
    for scenario in ["first", "second"]:
        client.post(
            "/api/select",
            json={"scenario": scenario, "qna": [], "weather": None, "options": [], "selected_option_id": None},
        )

    entries = client.get("/api/history").json()

    assert [entry["scenario"] for entry in entries] == ["second", "first"]


def test_favorite_toggle_updates_entry_and_appears_in_favorites(tmp_path):
    client = TestClient(_make_app(tmp_path))
    entry_id = client.post(
        "/api/select",
        json={"scenario": "gala", "qna": [], "weather": None, "options": [], "selected_option_id": None},
    ).json()["entry"]["id"]

    favorite_response = client.post(f"/api/history/{entry_id}/favorite", json={"favorite": True})

    assert favorite_response.status_code == 200
    assert favorite_response.json()["favorite"] is True

    favorites = client.get("/api/favorites").json()
    assert [entry["id"] for entry in favorites] == [entry_id]

    unfavorite_response = client.post(f"/api/history/{entry_id}/favorite", json={"favorite": False})
    assert unfavorite_response.json()["favorite"] is False
    assert client.get("/api/favorites").json() == []


def test_favorite_returns_404_for_unknown_entry(tmp_path):
    client = TestClient(_make_app(tmp_path))

    response = client.post("/api/history/does-not-exist/favorite", json={"favorite": True})

    assert response.status_code == 404


def test_favorites_returns_most_recent_first(tmp_path):
    client = TestClient(_make_app(tmp_path))
    ids = []
    for scenario in ["first", "second", "third"]:
        entry_id = client.post(
            "/api/select",
            json={"scenario": scenario, "qna": [], "weather": None, "options": [], "selected_option_id": None},
        ).json()["entry"]["id"]
        ids.append(entry_id)
        client.post(f"/api/history/{entry_id}/favorite", json={"favorite": True})

    favorites = client.get("/api/favorites").json()

    assert [entry["scenario"] for entry in favorites] == ["third", "second", "first"]
