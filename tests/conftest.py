"""Pytest configuration and fixtures."""
import pytest

from backend import claude_client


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
