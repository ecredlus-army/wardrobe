"""End-to-end lifecycle test: questions -> outfits -> select -> history.

Unlike the other route tests, this mocks ONLY subprocess.run (the actual boundary
with the external `claude` CLI) so the real prompt-building and JSON-parsing code
in claude_client.py runs for real. This is the one test proving the pipe from
scenario -> Claude prompt -> parsed response -> history record is actually
connected end to end.
"""
import json
import subprocess

from fastapi.testclient import TestClient

from backend import claude_client
from backend.main import create_app


def _make_app(tmp_path):
    (tmp_path / "images").mkdir()
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / "index.html").write_text("<html></html>")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "wardrobe.json").write_text(
        json.dumps(
            [
                {
                    "id": 1,
                    "category": "Blazer",
                    "color": "navy",
                    "brand": "Ann Taylor",
                    "fit_notes": "fitted",
                    "images": {"hang": "images/1_hang.jpg", "worn": "images/1_worn.jpg", "tag": "images/1_tag.jpg"},
                }
            ]
        )
    )
    return create_app(tmp_path)


def _envelope(result_payload: dict) -> str:
    return json.dumps({"is_error": False, "result": json.dumps(result_payload)})


def _fake_subprocess_run(args, capture_output=True, text=True, timeout=120):
    schema_index = args.index("--json-schema") + 1
    schema = json.loads(args[schema_index])

    if "options" in schema.get("properties", {}):
        payload = {
            "options": [
                {
                    "id": 1,
                    "items": [1],
                    "generic_items": [],
                    "rationale": "Blazer keeps it polished",
                    "weather_fit": None,
                    "occasion_fit": "casual day",
                },
                {
                    "id": 2,
                    "items": [1],
                    "generic_items": ["black flats"],
                    "rationale": "Comfortable alternative",
                    "weather_fit": None,
                    "occasion_fit": "casual day",
                },
                {
                    "id": 3,
                    "items": [1],
                    "generic_items": [],
                    "rationale": "Sharper look",
                    "weather_fit": None,
                    "occasion_fit": "casual day",
                },
            ],
            "packing_list": {"day_plan": [], "extras": []},
        }
    else:
        payload = {"needs_weather": False, "location_prompt": None, "date_prompt": None, "questions": []}

    return subprocess.CompletedProcess(args=args, returncode=0, stdout=_envelope(payload), stderr="")


def test_full_lifecycle_questions_to_outfits_to_select_to_history(tmp_path, monkeypatch):
    monkeypatch.setattr(claude_client.subprocess, "run", _fake_subprocess_run)

    client = TestClient(_make_app(tmp_path))

    questions_response = client.post("/api/questions", json={"scenario": "casual Tuesday at home"})
    assert questions_response.status_code == 200
    questions_body = questions_response.json()
    assert questions_body["needs_weather"] is False
    assert questions_body["questions"] == []

    outfits_response = client.post(
        "/api/outfits",
        json={"scenario": "casual Tuesday at home", "qna": [], "needs_weather": False},
    )
    assert outfits_response.status_code == 200
    outfits_body = outfits_response.json()
    assert len(outfits_body["options"]) == 3

    select_response = client.post(
        "/api/select",
        json={
            "scenario": "casual Tuesday at home",
            "qna": [],
            "weather": outfits_body["weather"],
            "options": outfits_body["options"],
            "selected_option_id": 2,
        },
    )
    assert select_response.status_code == 200
    assert select_response.json()["ok"] is True
    entry_id = select_response.json()["entry"]["id"]

    history_response = client.get("/api/history")
    assert history_response.status_code == 200
    history_body = history_response.json()
    assert len(history_body) == 1
    assert history_body[0]["scenario"] == "casual Tuesday at home"
    assert history_body[0]["selected_option_id"] == 2
    assert history_body[0]["id"] == entry_id

    # Prove favoriting actually persists and surfaces through /api/favorites --
    # not just that /api/select stored something.
    favorite_response = client.post(f"/api/history/{entry_id}/favorite", json={"favorite": True})
    assert favorite_response.status_code == 200
    favorites = client.get("/api/favorites").json()
    assert [entry["id"] for entry in favorites] == [entry_id]
