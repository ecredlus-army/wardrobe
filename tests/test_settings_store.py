from backend.settings_store import load_settings, save_settings


def test_load_settings_returns_none_when_missing(tmp_path):
    assert load_settings(tmp_path / "settings.json") is None


def test_save_then_load_round_trips(tmp_path):
    path = tmp_path / "nested" / "settings.json"

    saved = save_settings(path, "Austin, TX", 30.27, -97.74)

    assert saved == {"home_location": "Austin, TX", "lat": 30.27, "lon": -97.74}
    assert load_settings(path) == saved
