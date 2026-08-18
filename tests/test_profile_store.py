import json

from backend.profile_store import load_current_profile, load_profiles, save_current_profile

PROFILES = [{"id": "leena", "name": "Leena"}, {"id": "eric", "name": "Eric"}]


def test_load_profiles_returns_empty_list_when_missing(tmp_path):
    assert load_profiles(tmp_path / "profiles.json") == []


def test_load_profiles_returns_configured_list(tmp_path):
    path = tmp_path / "profiles.json"
    path.write_text(json.dumps(PROFILES))

    assert load_profiles(path) == PROFILES


def test_load_current_profile_defaults_to_first_profile_when_missing(tmp_path):
    assert load_current_profile(tmp_path / "current_profile.json", PROFILES) == "leena"


def test_load_current_profile_defaults_to_empty_string_when_no_profiles_configured(tmp_path):
    assert load_current_profile(tmp_path / "current_profile.json", []) == ""


def test_save_then_load_current_profile_round_trips(tmp_path):
    path = tmp_path / "nested" / "current_profile.json"

    save_current_profile(path, "eric")

    assert load_current_profile(path, PROFILES) == "eric"


def test_load_current_profile_falls_back_when_saved_profile_no_longer_exists(tmp_path):
    path = tmp_path / "current_profile.json"
    save_current_profile(path, "someone-deleted")

    assert load_current_profile(path, PROFILES) == "leena"
