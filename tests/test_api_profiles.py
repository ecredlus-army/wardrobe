import json

from fastapi.testclient import TestClient

from backend.main import create_app

PROFILES = [{"id": "leena", "name": "Leena"}, {"id": "eric", "name": "Eric"}]


def _make_multi_profile_app(tmp_path):
    (tmp_path / "images").mkdir()
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / "index.html").write_text("<html></html>")

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "profiles.json").write_text(json.dumps(PROFILES))

    leena_dir = data_dir / "profiles" / "leena"
    leena_dir.mkdir(parents=True)
    (leena_dir / "wardrobe.json").write_text(json.dumps([{"id": 1, "category": "Blazer", "color": "Forest green"}]))

    eric_dir = data_dir / "profiles" / "eric"
    eric_dir.mkdir(parents=True)
    (eric_dir / "wardrobe.json").write_text(json.dumps([]))

    return create_app(tmp_path)


def test_get_profiles_returns_configured_list(tmp_path):
    client = TestClient(_make_multi_profile_app(tmp_path))

    response = client.get("/api/profiles")

    assert response.status_code == 200
    assert response.json() == PROFILES


def test_get_profile_defaults_to_first_profile_when_unset(tmp_path):
    client = TestClient(_make_multi_profile_app(tmp_path))

    response = client.get("/api/profile")

    assert response.status_code == 200
    assert response.json() == {"profile": "leena"}


def test_post_profile_switches_active_profile(tmp_path):
    client = TestClient(_make_multi_profile_app(tmp_path))

    response = client.post("/api/profile", json={"profile": "eric"})

    assert response.status_code == 200
    assert response.json() == {"profile": "eric"}
    assert client.get("/api/profile").json() == {"profile": "eric"}


def test_post_profile_rejects_unknown_profile(tmp_path):
    client = TestClient(_make_multi_profile_app(tmp_path))

    response = client.post("/api/profile", json={"profile": "nonexistent"})

    assert response.status_code == 404


def test_switching_profile_isolates_wardrobe_data(tmp_path):
    client = TestClient(_make_multi_profile_app(tmp_path))

    # Starts on leena (the default first profile) with her one cataloged item.
    leena_wardrobe = client.get("/api/wardrobe").json()
    assert len(leena_wardrobe) == 1
    assert leena_wardrobe[0]["color"] == "Forest green"

    # Switch to eric -- his wardrobe is empty, completely independent of leena's.
    client.post("/api/profile", json={"profile": "eric"})
    assert client.get("/api/wardrobe").json() == []

    # Adding an item to eric's wardrobe must not appear in leena's.
    client.patch("/api/wardrobe/1", json={"color": "should not exist"})  # no item 1 in eric's wardrobe: 404 expected
    client.post("/api/profile", json={"profile": "leena"})
    assert client.get("/api/wardrobe").json()[0]["color"] == "Forest green"


def test_switching_profile_isolates_history(tmp_path):
    client = TestClient(_make_multi_profile_app(tmp_path))

    client.post(
        "/api/select",
        json={"scenario": "leena's dinner", "qna": [], "weather": None, "options": [], "selected_option_id": None},
    )

    client.post("/api/profile", json={"profile": "eric"})
    assert client.get("/api/history").json() == []

    client.post("/api/profile", json={"profile": "leena"})
    entries = client.get("/api/history").json()
    assert len(entries) == 1
    assert entries[0]["scenario"] == "leena's dinner"
