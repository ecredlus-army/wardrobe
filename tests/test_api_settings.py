# tests/test_api_settings.py
from fastapi.testclient import TestClient

from backend import weather
from tests.conftest import make_app

WARDROBE = [{"id": 1, "category": "Blazer"}]


def _make_app(tmp_path):
    return make_app(tmp_path, wardrobe=WARDROBE)


def test_get_wardrobe_returns_items(tmp_path):
    client = TestClient(_make_app(tmp_path))

    response = client.get("/api/wardrobe")

    assert response.status_code == 200
    assert response.json() == [{"id": 1, "category": "Blazer"}]


def test_patch_wardrobe_item_updates_and_persists(tmp_path):
    client = TestClient(_make_app(tmp_path))

    response = client.patch("/api/wardrobe/1", json={"color": "Forest green", "brand": "Ann Taylor"})

    assert response.status_code == 200
    assert response.json() == {"id": 1, "category": "Blazer", "color": "Forest green", "brand": "Ann Taylor"}
    # Persisted -- a fresh GET sees the same update, not just the PATCH response.
    assert client.get("/api/wardrobe").json()[0]["color"] == "Forest green"


def test_patch_wardrobe_item_omitted_fields_stay_untouched(tmp_path):
    client = TestClient(_make_app(tmp_path))
    client.patch("/api/wardrobe/1", json={"color": "Forest green"})

    response = client.patch("/api/wardrobe/1", json={"brand": "Ann Taylor"})

    assert response.status_code == 200
    assert response.json()["color"] == "Forest green"
    assert response.json()["brand"] == "Ann Taylor"


def test_patch_wardrobe_item_returns_404_for_missing_id(tmp_path):
    client = TestClient(_make_app(tmp_path))

    response = client.patch("/api/wardrobe/999", json={"color": "Navy"})

    assert response.status_code == 404


def test_patch_wardrobe_item_ignores_id_and_images_fields(tmp_path):
    client = TestClient(_make_app(tmp_path))

    response = client.patch("/api/wardrobe/1", json={"id": 999, "images": {"worn": "hacked.jpg"}, "color": "Navy"})

    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert "images" not in response.json()


def test_get_settings_returns_null_when_unset(tmp_path):
    client = TestClient(_make_app(tmp_path))

    response = client.get("/api/settings")

    assert response.status_code == 200
    assert response.json() is None


def test_post_settings_geocodes_and_saves(tmp_path, monkeypatch):
    monkeypatch.setattr(weather, "geocode", lambda location: {"name": "Austin", "lat": 30.27, "lon": -97.74})
    client = TestClient(_make_app(tmp_path))

    response = client.post("/api/settings", json={"home_location": "Austin"})

    assert response.status_code == 200
    assert response.json() == {"home_location": "Austin", "lat": 30.27, "lon": -97.74}
    assert client.get("/api/settings").json() == {"home_location": "Austin", "lat": 30.27, "lon": -97.74}


def test_post_settings_returns_400_on_bad_location(tmp_path, monkeypatch):
    def raise_error(location):
        raise weather.WeatherError("Could not find a location matching 'Nowhereville'")

    monkeypatch.setattr(weather, "geocode", raise_error)
    client = TestClient(_make_app(tmp_path))

    response = client.post("/api/settings", json={"home_location": "Nowhereville"})

    assert response.status_code == 400
