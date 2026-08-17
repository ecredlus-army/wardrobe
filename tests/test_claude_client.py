# tests/test_claude_client.py
import json
import subprocess

import pytest

from backend import claude_client


def _fake_completed_process(result_payload, is_error=False, returncode=0):
    envelope = {"is_error": is_error, "result": json.dumps(result_payload) if not is_error else result_payload}
    return subprocess.CompletedProcess(args=["claude"], returncode=returncode, stdout=json.dumps(envelope), stderr="")


def test_call_claude_parses_inner_json(monkeypatch):
    expected = {"questions": [], "is_trip_like": False}
    monkeypatch.setattr(
        claude_client.subprocess, "run", lambda *a, **k: _fake_completed_process(expected)
    )

    result = claude_client.call_claude("prompt", {"type": "object"})

    assert result == expected


def test_call_claude_retries_once_then_succeeds(monkeypatch):
    calls = {"count": 0}

    def fake_run(*args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 1:
            raise subprocess.TimeoutExpired(cmd="claude", timeout=120)
        return _fake_completed_process({"ok": True})

    monkeypatch.setattr(claude_client.subprocess, "run", fake_run)

    result = claude_client.call_claude("prompt", {"type": "object"})

    assert result == {"ok": True}
    assert calls["count"] == 2


def test_call_claude_retries_then_raises_on_missing_executable(monkeypatch):
    calls = {"count": 0}

    def fake_run(*args, **kwargs):
        calls["count"] += 1
        raise FileNotFoundError("claude: command not found")

    monkeypatch.setattr(claude_client.subprocess, "run", fake_run)

    with pytest.raises(claude_client.ClaudeCLIError):
        claude_client.call_claude("prompt", {"type": "object"})

    assert calls["count"] == 2


def test_call_claude_raises_when_executable_not_on_path_without_calling_subprocess(monkeypatch):
    monkeypatch.setattr(claude_client.shutil, "which", lambda name: None)

    def fail_if_called(*args, **kwargs):
        raise AssertionError("subprocess.run should not be called when the claude CLI is not on PATH")

    monkeypatch.setattr(claude_client.subprocess, "run", fail_if_called)

    with pytest.raises(claude_client.ClaudeCLIError):
        claude_client.call_claude("prompt", {"type": "object"})


def test_call_claude_raises_after_two_failures(monkeypatch):
    monkeypatch.setattr(
        claude_client.subprocess,
        "run",
        lambda *a, **k: _fake_completed_process("boom", is_error=True),
    )

    with pytest.raises(claude_client.ClaudeCLIError):
        claude_client.call_claude("prompt", {"type": "object"})


def test_ask_questions_builds_prompt_and_delegates_to_call_claude(monkeypatch):
    captured = {}

    def fake_call_claude(prompt, schema, timeout=120):
        captured["prompt"] = prompt
        captured["schema"] = schema
        return {"needs_weather": False, "location_prompt": None, "date_prompt": None, "questions": []}

    monkeypatch.setattr(claude_client, "call_claude", fake_call_claude)

    items = [{"id": 1, "category": "Blazer"}]
    result = claude_client.ask_questions("dinner tonight", items, [])

    assert result["questions"] == []
    assert "dinner tonight" in captured["prompt"]
    assert captured["schema"] is claude_client.schemas.QUESTIONS_SCHEMA


def test_ask_outfits_builds_prompt_and_delegates_to_call_claude(monkeypatch):
    captured = {}

    def fake_call_claude(prompt, schema, timeout=120):
        captured["prompt"] = prompt
        captured["schema"] = schema
        return {"options": [], "packing_list": []}

    monkeypatch.setattr(claude_client, "call_claude", fake_call_claude)

    items = [{"id": 1, "category": "Blazer", "color": "green", "brand": "Ann Taylor", "fit_notes": "fitted"}]
    qna = [{"question": "Where?", "answer": "Austin"}]
    weather = {"kind": "forecast", "days": []}

    result = claude_client.ask_outfits(
        "business trip", qna, weather, items, [], is_trip_like=True, trip_start="2026-08-20", trip_end="2026-08-22"
    )

    assert result == {"options": [], "packing_list": []}
    assert "business trip" in captured["prompt"]
    assert "Austin" in captured["prompt"]
    assert "id=1" in captured["prompt"]
    assert "This trip spans 3 days, from 2026-08-20 to 2026-08-22" in captured["prompt"]
    assert "day_plan" in captured["prompt"]
    assert "extras" in captured["prompt"]
    assert captured["schema"] is claude_client.schemas.OUTFITS_SCHEMA


def test_ask_outfits_handles_missing_weather(monkeypatch):
    monkeypatch.setattr(claude_client, "call_claude", lambda prompt, schema, timeout=120: {"options": [], "packing_list": []})

    result = claude_client.ask_outfits("casual day", [], None, [], [])

    assert result == {"options": [], "packing_list": []}


def test_ask_outfits_defaults_to_not_trip_like_and_asks_for_empty_packing_list(monkeypatch):
    captured = {}

    def fake_call_claude(prompt, schema, timeout=120):
        captured["prompt"] = prompt
        return {"options": [], "packing_list": []}

    monkeypatch.setattr(claude_client, "call_claude", fake_call_claude)

    claude_client.ask_outfits("casual Tuesday", [], None, [], [])

    assert "empty day_plan and empty extras" in captured["prompt"]


def test_ask_outfits_describes_trip_length_fallback_without_dates(monkeypatch):
    captured = {}

    def fake_call_claude(prompt, schema, timeout=120):
        captured["prompt"] = prompt
        return {"options": [], "packing_list": []}

    monkeypatch.setattr(claude_client, "call_claude", fake_call_claude)

    claude_client.ask_outfits("a work trip", [], None, [], [], is_trip_like=True)

    assert "multi-day trip (exact dates unknown)" in captured["prompt"]


def test_ask_outfits_describes_trip_length_fallback_with_unparseable_dates(monkeypatch):
    captured = {}

    def fake_call_claude(prompt, schema, timeout=120):
        captured["prompt"] = prompt
        return {"options": [], "packing_list": []}

    monkeypatch.setattr(claude_client, "call_claude", fake_call_claude)

    claude_client.ask_outfits(
        "a work trip", [], None, [], [], is_trip_like=True, trip_start="not-a-date", trip_end="also-not-a-date"
    )

    assert "This is a trip from not-a-date to also-not-a-date" in captured["prompt"]
