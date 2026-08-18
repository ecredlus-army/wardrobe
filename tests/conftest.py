"""Pytest configuration and fixtures."""
import json

import pytest

from backend import claude_client
from backend.main import create_app


def make_app(tmp_path, wardrobe=None, settings=None, profile_id="test"):
    """Builds a create_app(tmp_path) test instance with a single profile
    pre-populated -- the shared setup every API test file needs (frontend/
    images placeholders, a profiles.json + current_profile.json pointing at
    one profile, and that profile's wardrobe.json / optional settings.json).
    """
    (tmp_path / "images").mkdir(exist_ok=True)
    (tmp_path / "frontend").mkdir(exist_ok=True)
    (tmp_path / "frontend" / "index.html").write_text("<html></html>")

    data_dir = tmp_path / "data"
    data_dir.mkdir(exist_ok=True)
    (data_dir / "profiles.json").write_text(json.dumps([{"id": profile_id, "name": profile_id.title()}]))
    (data_dir / "current_profile.json").write_text(json.dumps({"profile": profile_id}))

    profile_dir = data_dir / "profiles" / profile_id
    profile_dir.mkdir(parents=True, exist_ok=True)
    (profile_dir / "wardrobe.json").write_text(json.dumps(wardrobe if wardrobe is not None else []))
    if settings is not None:
        (profile_dir / "settings.json").write_text(json.dumps(settings))

    return create_app(tmp_path)


@pytest.fixture(autouse=True)
def mock_shutil_which(monkeypatch):
    """
    Mock shutil.which to return a fake claude CLI path by default.

    This ensures tests that mock subprocess.run directly (without mocking shutil.which)
    will not fail when the real 'claude' CLI is not installed on the machine.

    Individual tests can override this by using monkeypatch in their own test function
    to provide different behavior (e.g. return None to test "CLI not found" case).
    """
    monkeypatch.setattr(claude_client.shutil, "which", lambda name: "/usr/bin/claude" if name == "claude" else None)
