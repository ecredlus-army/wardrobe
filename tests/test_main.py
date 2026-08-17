# tests/test_main.py
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app


def test_health_check(tmp_path):
    (tmp_path / "images").mkdir()
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / "index.html").write_text("<html></html>")

    client = TestClient(create_app(tmp_path))
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
