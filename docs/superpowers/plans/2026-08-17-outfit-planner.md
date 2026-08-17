# Outfit & Pack-List Planner Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local FastAPI + vanilla-JS web app that suggests outfits (using real wardrobe photos) and pack lists from a described scenario, using the local Claude Code CLI for reasoning and Open-Meteo for weather.

**Architecture:** Single FastAPI process serves a small JSON API and a static frontend. Pure-function store modules (`wardrobe_store`, `settings_store`, `history_store`) read/write flat JSON files under `data/`. `weather.py` wraps Open-Meteo (geocoding, forecast, historical-average fallback). `claude_client.py` shells out to the local `claude` CLI with `--json-schema` for structured, schema-validated responses — no text/markdown parsing. The frontend is a single-page app: scenario box → dynamic clarifying-question form → outfit carousel → selection saved to history.

**Tech Stack:** Python 3.10+, FastAPI, uvicorn, requests, pytest; vanilla HTML/CSS/JS frontend (no build step); local `claude` CLI.

**Spec:** [docs/superpowers/specs/2026-08-17-outfit-planner-design.md](../specs/2026-08-17-outfit-planner-design.md)

## Global Constraints

- No AI-generated images — every visual is a real photo from `images/`.
- No accounts/auth — single implicit local user, no login screen.
- No fine-tuning/embeddings — history is read back as plain text context in prompts.
- Must run unmodified on macOS and Windows (the folder is copied directly to a Windows laptop later; one machine runs it at a time).
- `subprocess` calls to `claude` use an argument list, never `shell=True`.
- All filesystem paths use `pathlib.Path`, built from the app's own base directory.
- `.venv/` must never be copied between machines — each machine creates its own from `requirements.txt`, and each machine needs its own independent `claude` CLI login.
- Carousel always shows exactly 3 outfit options.
- Data files: `data/wardrobe.json` (existing, read-only), `data/history.json` and `data/settings.json` (created at runtime, gitignored).

---

## Task 1: Project scaffolding and health check

**Files:**
- Create: `requirements.txt`
- Create: `backend/__init__.py` (empty)
- Create: `backend/main.py`
- Create: `frontend/index.html`
- Create: `frontend/styles.css`
- Create: `frontend/app.js`
- Test: `tests/test_main.py`
- Test: `tests/__init__.py` (empty)

**Interfaces:**
- Produces: `create_app(base_dir: pathlib.Path) -> fastapi.FastAPI` — every later task adds routes inside this function, above the two `app.mount(...)` calls at the end.

- [ ] **Step 1: Create `requirements.txt`**

```
fastapi>=0.110
uvicorn[standard]>=0.29
requests>=2.31
httpx>=0.27
pytest>=8.0
```

- [ ] **Step 2: Create the package init and empty test init**

`backend/__init__.py`: empty file.
`tests/__init__.py`: empty file.

- [ ] **Step 3: Write `backend/main.py`**

```python
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles


def create_app(base_dir: Path) -> FastAPI:
    app = FastAPI()
    data_dir = base_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    # --- future tasks insert new @app.get/@app.post routes above this line ---

    images_dir = base_dir / "images"
    if images_dir.exists():
        app.mount("/images", StaticFiles(directory=images_dir), name="images")

    frontend_dir = base_dir / "frontend"
    if frontend_dir.exists():
        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

    return app


app = create_app(Path(__file__).resolve().parent.parent)
```

- [ ] **Step 4: Write a placeholder frontend**

`frontend/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Outfit Planner</title>
  <link rel="stylesheet" href="/styles.css" />
</head>
<body>
  <div id="app">Loading…</div>
  <script src="/app.js"></script>
</body>
</html>
```

`frontend/styles.css`:

```css
body {
  font-family: -apple-system, Segoe UI, sans-serif;
  margin: 0;
  padding: 2rem;
  max-width: 900px;
  margin-inline: auto;
}
```

`frontend/app.js`:

```javascript
document.getElementById("app").textContent = "Outfit Planner backend is running.";
```

- [ ] **Step 5: Write the failing test**

```python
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
```

- [ ] **Step 6: Install dependencies and run the test to verify it passes**

Run: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && pytest tests/test_main.py -v`
Expected: PASS (1 passed)

- [ ] **Step 7: Commit**

```bash
git add requirements.txt backend frontend tests
git commit -m "feat: scaffold FastAPI app with health check"
```

---

## Task 2: Wardrobe store

**Files:**
- Create: `backend/wardrobe_store.py`
- Test: `tests/test_wardrobe_store.py`

**Interfaces:**
- Produces:
  - `load_wardrobe(path: Path) -> list[dict]`
  - `category_summary(items: list[dict]) -> str`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_wardrobe_store.py
import json

from backend.wardrobe_store import category_summary, load_wardrobe

SAMPLE = [
    {"id": 1, "category": "Blazer", "color": "Forest green"},
    {"id": 2, "category": "Blazer", "color": "Heather gray"},
    {"id": 3, "category": "Pants", "color": "Black"},
]


def test_load_wardrobe(tmp_path):
    path = tmp_path / "wardrobe.json"
    path.write_text(json.dumps(SAMPLE))

    items = load_wardrobe(path)

    assert len(items) == 3
    assert items[0]["category"] == "Blazer"


def test_category_summary_counts_and_sorts_alphabetically():
    assert category_summary(SAMPLE) == "2 Blazer, 1 Pants"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_wardrobe_store.py -v`
Expected: FAIL with "No module named 'backend.wardrobe_store'"

- [ ] **Step 3: Write `backend/wardrobe_store.py`**

```python
import json
from collections import Counter
from pathlib import Path


def load_wardrobe(path: Path) -> list[dict]:
    return json.loads(path.read_text())


def category_summary(items: list[dict]) -> str:
    counts = Counter(item["category"] for item in items)
    return ", ".join(f"{count} {category}" for category, count in sorted(counts.items()))
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_wardrobe_store.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/wardrobe_store.py tests/test_wardrobe_store.py
git commit -m "feat: add wardrobe_store for loading and summarizing wardrobe.json"
```

---

## Task 3: Settings store

**Files:**
- Create: `backend/settings_store.py`
- Test: `tests/test_settings_store.py`

**Interfaces:**
- Produces:
  - `load_settings(path: Path) -> dict | None`
  - `save_settings(path: Path, home_location: str, lat: float, lon: float) -> dict`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_settings_store.py
from backend.settings_store import load_settings, save_settings


def test_load_settings_returns_none_when_missing(tmp_path):
    assert load_settings(tmp_path / "settings.json") is None


def test_save_then_load_round_trips(tmp_path):
    path = tmp_path / "nested" / "settings.json"

    saved = save_settings(path, "Austin, TX", 30.27, -97.74)

    assert saved == {"home_location": "Austin, TX", "lat": 30.27, "lon": -97.74}
    assert load_settings(path) == saved
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_settings_store.py -v`
Expected: FAIL with "No module named 'backend.settings_store'"

- [ ] **Step 3: Write `backend/settings_store.py`**

```python
import json
from pathlib import Path


def load_settings(path: Path) -> dict | None:
    if not path.exists():
        return None
    return json.loads(path.read_text())


def save_settings(path: Path, home_location: str, lat: float, lon: float) -> dict:
    settings = {"home_location": home_location, "lat": lat, "lon": lon}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2))
    return settings
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_settings_store.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/settings_store.py tests/test_settings_store.py
git commit -m "feat: add settings_store for home location persistence"
```

---

## Task 4: History store

**Files:**
- Create: `backend/history_store.py`
- Test: `tests/test_history_store.py`

**Interfaces:**
- Produces:
  - `load_history(path: Path) -> list[dict]`
  - `append_history(path: Path, entry: dict) -> None`
  - `recent_history_summary(history: list[dict], limit: int = 15) -> str`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_history_store.py
from backend.history_store import append_history, load_history, recent_history_summary


def test_load_history_returns_empty_list_when_missing(tmp_path):
    assert load_history(tmp_path / "history.json") == []


def test_append_history_creates_and_grows_file(tmp_path):
    path = tmp_path / "nested" / "history.json"

    append_history(path, {"scenario": "first"})
    append_history(path, {"scenario": "second"})

    history = load_history(path)
    assert [entry["scenario"] for entry in history] == ["first", "second"]


def test_recent_history_summary_empty():
    assert recent_history_summary([]) == "(no past choices yet)"


def test_recent_history_summary_reports_chosen_and_skipped_entries():
    history = [
        {
            "scenario": "work meeting",
            "options": [{"id": 1, "rationale": "polished and professional"}],
            "selected_option_id": 1,
        },
        {"scenario": "weekend errands", "options": [{"id": 5, "rationale": "casual"}], "selected_option_id": None},
    ]

    summary = recent_history_summary(history)

    assert "work meeting" in summary
    assert "polished and professional" in summary
    assert "none of the options were chosen" in summary


def test_recent_history_summary_respects_limit():
    history = [{"scenario": str(i), "options": [], "selected_option_id": None} for i in range(20)]

    summary = recent_history_summary(history, limit=3)

    assert summary.count("Scenario:") == 3
    assert "'19'" in summary
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_history_store.py -v`
Expected: FAIL with "No module named 'backend.history_store'"

- [ ] **Step 3: Write `backend/history_store.py`**

```python
import json
from pathlib import Path


def load_history(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return json.loads(path.read_text())


def append_history(path: Path, entry: dict) -> None:
    history = load_history(path)
    history.append(entry)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(history, indent=2))


def recent_history_summary(history: list[dict], limit: int = 15) -> str:
    if not history:
        return "(no past choices yet)"

    lines = []
    for entry in history[-limit:]:
        options = entry.get("options") or []
        selected_id = entry.get("selected_option_id")
        chosen = next((o for o in options if o.get("id") == selected_id), None) if selected_id is not None else None
        scenario = entry.get("scenario", "")
        if chosen:
            lines.append(f"- Scenario: {scenario!r} -> chose: {chosen.get('rationale', '')}")
        else:
            lines.append(f"- Scenario: {scenario!r} -> none of the options were chosen")
    return "\n".join(lines)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_history_store.py -v`
Expected: PASS (5 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/history_store.py tests/test_history_store.py
git commit -m "feat: add history_store for saving and summarizing past choices"
```

---

## Task 5: Weather client

**Files:**
- Create: `backend/weather.py`
- Test: `tests/test_weather.py`

**Interfaces:**
- Produces:
  - `class WeatherError(Exception)`
  - `geocode(location: str) -> dict` — `{"name": str, "lat": float, "lon": float}`
  - `get_forecast(lat: float, lon: float, start_date: date, end_date: date) -> list[dict]` — each day `{"date": str, "temp_max": float, "temp_min": float, "precipitation_probability": int}`
  - `get_historical_average(lat: float, lon: float, start_date: date, end_date: date, years_back: int = 5) -> list[dict]` — same day shape
  - `get_weather_for_range(lat: float, lon: float, start_date: date, end_date: date, today: date) -> dict` — `{"kind": "forecast" | "historical_average", "days": [...]}`
  - `summarize_for_prompt(weather: dict) -> str`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_weather.py
from datetime import date

import pytest

from backend import weather


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


def test_geocode_returns_first_result(monkeypatch):
    def fake_get(url, params, timeout):
        assert "geocoding-api" in url
        return FakeResponse({"results": [{"name": "Austin", "latitude": 30.27, "longitude": -97.74}]})

    monkeypatch.setattr(weather.requests, "get", fake_get)

    result = weather.geocode("Austin")

    assert result == {"name": "Austin", "lat": 30.27, "lon": -97.74}


def test_geocode_raises_when_no_results(monkeypatch):
    monkeypatch.setattr(weather.requests, "get", lambda url, params, timeout: FakeResponse({"results": []}))

    with pytest.raises(weather.WeatherError):
        weather.geocode("Nowhereville")


def test_geocode_wraps_connection_failure_as_weather_error(monkeypatch):
    def raise_connection_error(url, params, timeout):
        raise weather.requests.RequestException("network unreachable")

    monkeypatch.setattr(weather.requests, "get", raise_connection_error)

    with pytest.raises(weather.WeatherError):
        weather.geocode("Austin")


def test_get_forecast_wraps_connection_failure_as_weather_error(monkeypatch):
    def raise_connection_error(url, params, timeout):
        raise weather.requests.RequestException("network unreachable")

    monkeypatch.setattr(weather.requests, "get", raise_connection_error)

    with pytest.raises(weather.WeatherError):
        weather.get_forecast(30.27, -97.74, date(2026, 8, 20), date(2026, 8, 21))


def test_get_forecast_zips_daily_arrays(monkeypatch):
    payload = {
        "daily": {
            "time": ["2026-08-20", "2026-08-21"],
            "temperature_2m_max": [95.0, 97.0],
            "temperature_2m_min": [75.0, 76.0],
            "precipitation_probability_max": [10, 40],
        }
    }
    monkeypatch.setattr(weather.requests, "get", lambda url, params, timeout: FakeResponse(payload))

    days = weather.get_forecast(30.27, -97.74, date(2026, 8, 20), date(2026, 8, 21))

    assert days == [
        {"date": "2026-08-20", "temp_max": 95.0, "temp_min": 75.0, "precipitation_probability": 10},
        {"date": "2026-08-21", "temp_max": 97.0, "temp_min": 76.0, "precipitation_probability": 40},
    ]


def test_get_weather_for_range_uses_forecast_within_15_days(monkeypatch):
    monkeypatch.setattr(weather, "get_forecast", lambda *a, **k: [{"date": "x"}])
    monkeypatch.setattr(weather, "get_historical_average", lambda *a, **k: [{"date": "should not be used"}])

    result = weather.get_weather_for_range(
        30.27, -97.74, date(2026, 8, 20), date(2026, 8, 21), today=date(2026, 8, 10)
    )

    assert result == {"kind": "forecast", "days": [{"date": "x"}]}


def test_get_weather_for_range_uses_historical_beyond_15_days(monkeypatch):
    monkeypatch.setattr(weather, "get_forecast", lambda *a, **k: [{"date": "should not be used"}])
    monkeypatch.setattr(weather, "get_historical_average", lambda *a, **k: [{"date": "typical"}])

    result = weather.get_weather_for_range(
        30.27, -97.74, date(2026, 12, 1), date(2026, 12, 2), today=date(2026, 8, 10)
    )

    assert result == {"kind": "historical_average", "days": [{"date": "typical"}]}


def test_summarize_for_prompt_labels_forecast_vs_historical():
    forecast_text = weather.summarize_for_prompt(
        {"kind": "forecast", "days": [{"date": "2026-08-20", "temp_max": 95.0, "temp_min": 75.0, "precipitation_probability": 10}]}
    )
    historical_text = weather.summarize_for_prompt({"kind": "historical_average", "days": []})

    assert "Forecast" in forecast_text
    assert "95" in forecast_text
    assert "Typical" in historical_text
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_weather.py -v`
Expected: FAIL with "No module named 'backend.weather'"

- [ ] **Step 3: Write `backend/weather.py`**

```python
from collections import defaultdict
from datetime import date, timedelta

import requests

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
DAILY_FIELDS = "temperature_2m_max,temperature_2m_min,precipitation_probability_max"


class WeatherError(Exception):
    pass


def geocode(location: str) -> dict:
    try:
        response = requests.get(GEOCODE_URL, params={"name": location, "count": 1}, timeout=10)
        response.raise_for_status()
    except requests.RequestException as error:
        raise WeatherError(f"Could not reach the weather service: {error}") from error
    results = response.json().get("results") or []
    if not results:
        raise WeatherError(f"Could not find a location matching '{location}'")
    top = results[0]
    return {"name": top["name"], "lat": top["latitude"], "lon": top["longitude"]}


def _zip_daily(daily: dict) -> list[dict]:
    dates = daily.get("time", [])
    highs = daily.get("temperature_2m_max", [])
    lows = daily.get("temperature_2m_min", [])
    precip = daily.get("precipitation_probability_max", [])
    return [
        {"date": d, "temp_max": h, "temp_min": l, "precipitation_probability": p}
        for d, h, l, p in zip(dates, highs, lows, precip)
    ]


def get_forecast(lat: float, lon: float, start_date: date, end_date: date) -> list[dict]:
    try:
        response = requests.get(
            FORECAST_URL,
            params={
                "latitude": lat,
                "longitude": lon,
                "daily": DAILY_FIELDS,
                "temperature_unit": "fahrenheit",
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "timezone": "auto",
            },
            timeout=10,
        )
        response.raise_for_status()
    except requests.RequestException as error:
        raise WeatherError(f"Could not reach the weather service: {error}") from error
    return _zip_daily(response.json().get("daily") or {})


def get_historical_average(lat: float, lon: float, start_date: date, end_date: date, years_back: int = 5) -> list[dict]:
    sums: dict[str, dict] = defaultdict(lambda: {"temp_max": 0.0, "temp_min": 0.0, "precipitation_probability": 0.0, "n": 0})

    for years in range(1, years_back + 1):
        try:
            past_start = start_date.replace(year=start_date.year - years)
            past_end = end_date.replace(year=end_date.year - years)
        except ValueError:
            continue  # Feb 29 requested in a year with no leap day; skip that year

        try:
            response = requests.get(
                ARCHIVE_URL,
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "daily": DAILY_FIELDS,
                    "temperature_unit": "fahrenheit",
                    "start_date": past_start.isoformat(),
                    "end_date": past_end.isoformat(),
                    "timezone": "auto",
                },
                timeout=10,
            )
            response.raise_for_status()
        except requests.RequestException as error:
            raise WeatherError(f"Could not reach the weather service: {error}") from error

        for offset, day in enumerate(_zip_daily(response.json().get("daily") or {})):
            bucket_date = (start_date + timedelta(days=offset)).isoformat()
            bucket = sums[bucket_date]
            bucket["temp_max"] += day["temp_max"] or 0
            bucket["temp_min"] += day["temp_min"] or 0
            bucket["precipitation_probability"] += day["precipitation_probability"] or 0
            bucket["n"] += 1

    return [
        {
            "date": bucket_date,
            "temp_max": bucket["temp_max"] / bucket["n"],
            "temp_min": bucket["temp_min"] / bucket["n"],
            "precipitation_probability": round(bucket["precipitation_probability"] / bucket["n"]),
        }
        for bucket_date, bucket in sorted(sums.items())
        if bucket["n"] > 0
    ]


def get_weather_for_range(lat: float, lon: float, start_date: date, end_date: date, today: date) -> dict:
    if (start_date - today).days <= 15:
        return {"kind": "forecast", "days": get_forecast(lat, lon, start_date, end_date)}
    return {"kind": "historical_average", "days": get_historical_average(lat, lon, start_date, end_date)}


def summarize_for_prompt(weather: dict) -> str:
    label = "Forecast" if weather.get("kind") == "forecast" else "Typical (historical average)"
    lines = [f"{label} weather:"]
    for day in weather.get("days", []):
        lines.append(
            f"- {day['date']}: high {day['temp_max']:.0f}°F, low {day['temp_min']:.0f}°F, "
            f"{day['precipitation_probability']}% chance of precipitation"
        )
    return "\n".join(lines)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_weather.py -v`
Expected: PASS (9 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/weather.py tests/test_weather.py
git commit -m "feat: add Open-Meteo weather client with historical-average fallback"
```

---

## Task 6: Schemas and Claude CLI client

**Files:**
- Create: `backend/schemas.py`
- Create: `backend/claude_client.py`
- Test: `tests/test_claude_client.py`

**Interfaces:**
- Consumes: `wardrobe_store.category_summary`, `history_store.recent_history_summary`, `weather.summarize_for_prompt` (Tasks 2, 4, 5)
- Produces:
  - `schemas.QUESTIONS_SCHEMA: dict`, `schemas.OUTFITS_SCHEMA: dict`
  - `class ClaudeCLIError(Exception)`
  - `call_claude(prompt: str, schema: dict, timeout: int = 120) -> dict`
  - `ask_questions(scenario: str, wardrobe_items: list[dict], history: list[dict]) -> dict`
  - `ask_outfits(scenario: str, qna: list[dict], weather: dict | None, wardrobe_items: list[dict], history: list[dict]) -> dict`

- [ ] **Step 1: Write `backend/schemas.py`**

```python
QUESTIONS_SCHEMA = {
    "type": "object",
    "properties": {
        "needs_weather": {"type": "boolean"},
        "location_prompt": {"type": ["string", "null"]},
        "date_prompt": {"type": ["string", "null"]},
        "questions": {"type": "array", "items": {"type": "string"}, "maxItems": 4},
    },
    "required": ["needs_weather", "location_prompt", "date_prompt", "questions"],
}

OUTFITS_SCHEMA = {
    "type": "object",
    "properties": {
        "options": {
            "type": "array",
            "minItems": 3,
            "maxItems": 3,
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "items": {"type": "array", "items": {"type": "integer"}},
                    "generic_items": {"type": "array", "items": {"type": "string"}},
                    "rationale": {"type": "string"},
                    "weather_fit": {"type": ["string", "null"]},
                    "occasion_fit": {"type": "string"},
                },
                "required": ["id", "items", "generic_items", "rationale", "weather_fit", "occasion_fit"],
            },
        }
    },
    "required": ["options"],
}
```

- [ ] **Step 2: Write the failing tests**

```python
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
        return {"options": []}

    monkeypatch.setattr(claude_client, "call_claude", fake_call_claude)

    items = [{"id": 1, "category": "Blazer", "color": "green", "brand": "Ann Taylor", "fit_notes": "fitted"}]
    qna = [{"question": "Where?", "answer": "Austin"}]
    weather = {"kind": "forecast", "days": []}

    result = claude_client.ask_outfits("business trip", qna, weather, items, [])

    assert result == {"options": []}
    assert "business trip" in captured["prompt"]
    assert "Austin" in captured["prompt"]
    assert "id=1" in captured["prompt"]
    assert captured["schema"] is claude_client.schemas.OUTFITS_SCHEMA


def test_ask_outfits_handles_missing_weather(monkeypatch):
    monkeypatch.setattr(claude_client, "call_claude", lambda prompt, schema, timeout=120: {"options": []})

    result = claude_client.ask_outfits("casual day", [], None, [], [])

    assert result == {"options": []}
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `pytest tests/test_claude_client.py -v`
Expected: FAIL with "No module named 'backend.claude_client'"

- [ ] **Step 4: Write `backend/claude_client.py`**

```python
import json
import subprocess

from . import history_store, schemas, wardrobe_store, weather as weather_module


class ClaudeCLIError(Exception):
    pass


def _run_claude(prompt: str, schema: dict, timeout: int) -> dict:
    proc = subprocess.run(
        ["claude", "-p", prompt, "--output-format", "json", "--json-schema", json.dumps(schema), "--allowedTools", ""],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if proc.returncode != 0:
        raise ClaudeCLIError(f"claude exited {proc.returncode}: {proc.stderr.strip()}")
    envelope = json.loads(proc.stdout)
    if envelope.get("is_error"):
        raise ClaudeCLIError(str(envelope.get("result", "unknown Claude CLI error")))
    return json.loads(envelope["result"])


def call_claude(prompt: str, schema: dict, timeout: int = 120) -> dict:
    try:
        return _run_claude(prompt, schema, timeout)
    except (subprocess.TimeoutExpired, ClaudeCLIError, json.JSONDecodeError, KeyError) as first_error:
        try:
            return _run_claude(prompt, schema, timeout)
        except (subprocess.TimeoutExpired, ClaudeCLIError, json.JSONDecodeError, KeyError) as second_error:
            raise ClaudeCLIError(
                f"Claude CLI failed twice: first={first_error!r}, second={second_error!r}"
            ) from second_error


def build_questions_prompt(scenario: str, wardrobe_summary: str, history_summary: str) -> str:
    return (
        "You are a personal styling assistant helping pick an outfit from the user's real wardrobe.\n\n"
        f"Wardrobe on hand (by category):\n{wardrobe_summary}\n\n"
        f"Recent past choices (most recent last):\n{history_summary}\n\n"
        f"Scenario the user described:\n{scenario}\n\n"
        "Decide what, if anything, you need to ask before suggesting outfits. Ask at most 4 questions "
        "total. If the scenario is a trip, appointment, or event where weather at a specific place and "
        "time would change what to wear, set needs_weather to true and fill in location_prompt (a short "
        "question asking where) and date_prompt (a short question asking which dates) -- these two count "
        "toward your 4-question budget. Put any other clarifying questions (formality, indoor/outdoor, "
        "laundry status, etc.) in the questions array. If the scenario is ordinary day-to-day dressing "
        "and no real ambiguity remains, return needs_weather=false, both prompts null, and an empty "
        "questions array."
    )


def build_outfits_prompt(scenario: str, qna: list[dict], weather: dict | None, wardrobe_items: list[dict], history_summary: str) -> str:
    qna_text = "\n".join(f"Q: {item['question']}\nA: {item['answer']}" for item in qna) or "(none)"
    weather_text = weather_module.summarize_for_prompt(weather) if weather else "(no weather data available)"
    items_text = "\n".join(
        f"id={item['id']} | {item['category']} | {item.get('color') or 'unknown color'} | "
        f"{item.get('brand') or 'unknown brand'} | {item.get('fit_notes') or ''}"
        for item in wardrobe_items
    )
    return (
        "You are a personal styling assistant. Suggest outfits using ONLY the real wardrobe items listed "
        "below by their id -- never invent an id. You may also suggest generic items (e.g. shoes, "
        "outerwear, accessories) as plain text when the wardrobe has no cataloged item for a category the "
        "outfit needs.\n\n"
        f"Wardrobe items:\n{items_text}\n\n"
        f"Scenario:\n{scenario}\n\n"
        f"Clarifying answers:\n{qna_text}\n\n"
        f"Weather:\n{weather_text}\n\n"
        f"Recent past choices (most recent last):\n{history_summary}\n\n"
        "Return exactly 3 distinct outfit options. For each, list the wardrobe item ids used, any "
        "generic items as short text, a one-sentence rationale, how it suits the weather (or null if no "
        "weather data), and how it suits the occasion."
    )


def ask_questions(scenario: str, wardrobe_items: list[dict], history: list[dict]) -> dict:
    prompt = build_questions_prompt(
        scenario, wardrobe_store.category_summary(wardrobe_items), history_store.recent_history_summary(history)
    )
    return call_claude(prompt, schemas.QUESTIONS_SCHEMA)


def ask_outfits(scenario: str, qna: list[dict], weather: dict | None, wardrobe_items: list[dict], history: list[dict]) -> dict:
    prompt = build_outfits_prompt(
        scenario, qna, weather, wardrobe_items, history_store.recent_history_summary(history)
    )
    return call_claude(prompt, schemas.OUTFITS_SCHEMA)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/test_claude_client.py -v`
Expected: PASS (6 passed)

- [ ] **Step 6: Commit**

```bash
git add backend/schemas.py backend/claude_client.py tests/test_claude_client.py
git commit -m "feat: add claude_client for schema-validated Claude CLI calls"
```

---

## Task 7: Wardrobe and settings API endpoints

**Files:**
- Modify: `backend/main.py`
- Test: `tests/test_api_settings.py`

**Interfaces:**
- Consumes: `wardrobe_store.load_wardrobe`, `settings_store.load_settings`, `settings_store.save_settings`, `weather.geocode`, `weather.WeatherError` (Tasks 2, 3, 5)
- Produces: `GET /api/wardrobe`, `GET /api/settings`, `POST /api/settings` routes on the app from `create_app`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_api_settings.py
import json

from fastapi.testclient import TestClient

from backend import weather
from backend.main import create_app


def _make_app(tmp_path):
    (tmp_path / "images").mkdir()
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / "index.html").write_text("<html></html>")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "wardrobe.json").write_text(json.dumps([{"id": 1, "category": "Blazer"}]))
    return create_app(tmp_path)


def test_get_wardrobe_returns_items(tmp_path):
    client = TestClient(_make_app(tmp_path))

    response = client.get("/api/wardrobe")

    assert response.status_code == 200
    assert response.json() == [{"id": 1, "category": "Blazer"}]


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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_api_settings.py -v`
Expected: FAIL with 404s (routes don't exist yet)

- [ ] **Step 3: Modify `backend/main.py`**

Update the existing `from fastapi import FastAPI` line to:

```python
from fastapi import FastAPI, HTTPException
```

Add these new imports below it:

```python
from pydantic import BaseModel

from . import settings_store, wardrobe_store, weather
```

Add this model above `create_app`:

```python
class SettingsRequest(BaseModel):
    home_location: str
```

Insert these three routes inside `create_app`, directly above the `# --- future tasks insert new @app.get/@app.post routes above this line ---` marker (leave the marker comment in place for the next task):

```python
    @app.get("/api/wardrobe")
    def get_wardrobe():
        return wardrobe_store.load_wardrobe(data_dir / "wardrobe.json")

    @app.get("/api/settings")
    def get_settings():
        return settings_store.load_settings(data_dir / "settings.json")

    @app.post("/api/settings")
    def post_settings(req: SettingsRequest):
        try:
            geo = weather.geocode(req.home_location)
        except weather.WeatherError as error:
            raise HTTPException(status_code=400, detail=str(error))
        return settings_store.save_settings(data_dir / "settings.json", geo["name"], geo["lat"], geo["lon"])
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_api_settings.py -v`
Expected: PASS (4 passed)

- [ ] **Step 5: Run the full test suite to check for regressions**

Run: `pytest -v`
Expected: All tests still pass

- [ ] **Step 6: Commit**

```bash
git add backend/main.py tests/test_api_settings.py
git commit -m "feat: add wardrobe and settings API endpoints"
```

---

## Task 8: Questions and outfits API endpoints

**Files:**
- Modify: `backend/main.py`
- Test: `tests/test_api_outfits.py`

**Interfaces:**
- Consumes: `claude_client.ask_questions`, `claude_client.ask_outfits`, `claude_client.ClaudeCLIError`, `weather.geocode`, `weather.get_weather_for_range`, `weather.WeatherError`, `history_store.load_history`, `settings_store.load_settings` (Tasks 2-6)
- Produces: `POST /api/questions`, `POST /api/outfits` routes.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_api_outfits.py
import json
from datetime import date

from fastapi.testclient import TestClient

from backend import claude_client, weather
from backend.main import create_app


def _make_app(tmp_path, settings=None):
    (tmp_path / "images").mkdir()
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / "index.html").write_text("<html></html>")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "wardrobe.json").write_text(json.dumps([{"id": 1, "category": "Blazer"}]))
    if settings is not None:
        (tmp_path / "data" / "settings.json").write_text(json.dumps(settings))
    return create_app(tmp_path)


def test_post_questions_returns_claude_result(tmp_path, monkeypatch):
    monkeypatch.setattr(
        claude_client,
        "ask_questions",
        lambda scenario, items, history: {
            "needs_weather": True,
            "location_prompt": "Where are you headed?",
            "date_prompt": "What dates?",
            "questions": ["Business casual or formal?"],
        },
    )
    client = TestClient(_make_app(tmp_path))

    response = client.post("/api/questions", json={"scenario": "conference trip"})

    assert response.status_code == 200
    body = response.json()
    assert body["needs_weather"] is True
    assert body["questions"] == ["Business casual or formal?"]


def test_post_questions_returns_502_on_claude_failure(tmp_path, monkeypatch):
    def raise_error(scenario, items, history):
        raise claude_client.ClaudeCLIError("boom")

    monkeypatch.setattr(claude_client, "ask_questions", raise_error)
    client = TestClient(_make_app(tmp_path))

    response = client.post("/api/questions", json={"scenario": "conference trip"})

    assert response.status_code == 502


def test_post_outfits_resolves_weather_from_location_when_trip_like(tmp_path, monkeypatch):
    monkeypatch.setattr(weather, "geocode", lambda location: {"name": "Austin", "lat": 30.27, "lon": -97.74})
    monkeypatch.setattr(
        weather, "get_weather_for_range", lambda lat, lon, start, end, today: {"kind": "forecast", "days": []}
    )
    captured = {}

    def fake_ask_outfits(scenario, qna, weather_payload, items, history):
        captured["weather_payload"] = weather_payload
        return {"options": [{"id": 1, "items": [1], "generic_items": [], "rationale": "r", "weather_fit": None, "occasion_fit": "o"}]}

    monkeypatch.setattr(claude_client, "ask_outfits", fake_ask_outfits)
    client = TestClient(_make_app(tmp_path))

    response = client.post(
        "/api/outfits",
        json={
            "scenario": "conference trip",
            "qna": [{"question": "Business casual or formal?", "answer": "Business casual"}],
            "needs_weather": True,
            "location": "Austin",
            "date_start": "2026-08-20",
            "date_end": "2026-08-22",
        },
    )

    assert response.status_code == 200
    assert response.json()["weather"] == {"kind": "forecast", "days": []}
    assert len(response.json()["options"]) == 1
    assert captured["weather_payload"] == {"kind": "forecast", "days": []}


def test_post_outfits_uses_saved_home_location_when_not_trip_like(tmp_path, monkeypatch):
    monkeypatch.setattr(
        weather, "get_weather_for_range", lambda lat, lon, start, end, today: {"kind": "forecast", "days": []}
    )
    monkeypatch.setattr(claude_client, "ask_outfits", lambda *a, **k: {"options": []})
    client = TestClient(_make_app(tmp_path, settings={"home_location": "Austin", "lat": 30.27, "lon": -97.74}))

    response = client.post("/api/outfits", json={"scenario": "casual Tuesday", "needs_weather": False})

    assert response.status_code == 200
    assert response.json()["weather"] == {"kind": "forecast", "days": []}


def test_post_outfits_skips_weather_when_no_home_location_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(claude_client, "ask_outfits", lambda *a, **k: {"options": []})
    client = TestClient(_make_app(tmp_path))

    response = client.post("/api/outfits", json={"scenario": "casual Tuesday", "needs_weather": False})

    assert response.status_code == 200
    assert response.json()["weather"] is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_api_outfits.py -v`
Expected: FAIL with 404s (routes don't exist yet)

- [ ] **Step 3: Modify `backend/main.py`**

Add a new import line for `date`:

```python
from datetime import date
```

Update the `from . import settings_store, wardrobe_store, weather` line (added in Task 7) to:

```python
from . import claude_client, history_store, settings_store, wardrobe_store, weather
```

Add these models above `create_app`:

```python
class QnaItem(BaseModel):
    question: str
    answer: str


class ScenarioRequest(BaseModel):
    scenario: str


class OutfitsRequest(BaseModel):
    scenario: str
    qna: list[QnaItem] = []
    needs_weather: bool = False
    location: str | None = None
    date_start: str | None = None
    date_end: str | None = None
```

Insert these two routes inside `create_app`, directly above the `# --- future tasks insert new @app.get/@app.post routes above this line ---` marker:

```python
    @app.post("/api/questions")
    def post_questions(req: ScenarioRequest):
        items = wardrobe_store.load_wardrobe(data_dir / "wardrobe.json")
        history = history_store.load_history(data_dir / "history.json")
        try:
            return claude_client.ask_questions(req.scenario, items, history)
        except claude_client.ClaudeCLIError as error:
            raise HTTPException(status_code=502, detail=str(error))

    @app.post("/api/outfits")
    def post_outfits(req: OutfitsRequest):
        items = wardrobe_store.load_wardrobe(data_dir / "wardrobe.json")
        history = history_store.load_history(data_dir / "history.json")
        weather_payload = None

        if req.needs_weather and req.location and req.date_start and req.date_end:
            try:
                geo = weather.geocode(req.location)
                weather_payload = weather.get_weather_for_range(
                    geo["lat"],
                    geo["lon"],
                    date.fromisoformat(req.date_start),
                    date.fromisoformat(req.date_end),
                    today=date.today(),
                )
            except weather.WeatherError as error:
                weather_payload = {"error": str(error)}
        elif not req.needs_weather:
            settings = settings_store.load_settings(data_dir / "settings.json")
            if settings:
                try:
                    today = date.today()
                    weather_payload = weather.get_weather_for_range(
                        settings["lat"], settings["lon"], today, today, today=today
                    )
                except weather.WeatherError:
                    weather_payload = None

        qna = [item.model_dump() for item in req.qna]
        try:
            result = claude_client.ask_outfits(req.scenario, qna, weather_payload, items, history)
        except claude_client.ClaudeCLIError as error:
            raise HTTPException(status_code=502, detail=str(error))

        return {"weather": weather_payload, "options": result["options"]}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_api_outfits.py -v`
Expected: PASS (5 passed)

- [ ] **Step 5: Run the full test suite to check for regressions**

Run: `pytest -v`
Expected: All tests still pass

- [ ] **Step 6: Commit**

```bash
git add backend/main.py tests/test_api_outfits.py
git commit -m "feat: add questions and outfits API endpoints with weather resolution"
```

---

## Task 9: Selection and history API endpoints

**Files:**
- Modify: `backend/main.py`
- Test: `tests/test_api_history.py`

**Interfaces:**
- Consumes: `history_store.append_history`, `history_store.load_history` (Task 4)
- Produces: `POST /api/select`, `GET /api/history` routes.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_api_history.py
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
    assert select_response.json() == {"ok": True}

    history_response = client.get("/api/history")
    entries = history_response.json()
    assert len(entries) == 1
    assert entries[0]["scenario"] == "dinner out"
    assert "timestamp" in entries[0]


def test_history_returns_most_recent_first(tmp_path):
    client = TestClient(_make_app(tmp_path))
    for scenario in ["first", "second"]:
        client.post(
            "/api/select",
            json={"scenario": scenario, "qna": [], "weather": None, "options": [], "selected_option_id": None},
        )

    entries = client.get("/api/history").json()

    assert [entry["scenario"] for entry in entries] == ["second", "first"]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_api_history.py -v`
Expected: FAIL with 404s (routes don't exist yet)

- [ ] **Step 3: Modify `backend/main.py`**

Add this model above `create_app`:

```python
class SelectRequest(BaseModel):
    scenario: str
    qna: list[QnaItem] = []
    weather: dict | None = None
    options: list[dict]
    selected_option_id: int | None = None
    note: str | None = None
```

Update the `from datetime import date` line (added in Task 8) to:

```python
from datetime import date, datetime, timezone
```

Insert these two routes inside `create_app`, directly above the `# --- future tasks insert new @app.get/@app.post routes above this line ---` marker:

```python
    @app.post("/api/select")
    def post_select(req: SelectRequest):
        entry = req.model_dump()
        entry["timestamp"] = datetime.now(timezone.utc).isoformat()
        history_store.append_history(data_dir / "history.json", entry)
        return {"ok": True}

    @app.get("/api/history")
    def get_history():
        return list(reversed(history_store.load_history(data_dir / "history.json")))
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_api_history.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Run the full test suite to check for regressions**

Run: `pytest -v`
Expected: All tests still pass

- [ ] **Step 6: Commit**

```bash
git add backend/main.py tests/test_api_history.py
git commit -m "feat: add select and history API endpoints"
```

---

## Task 10: Frontend UI

**Files:**
- Modify: `frontend/index.html`
- Modify: `frontend/styles.css`
- Modify: `frontend/app.js`

**Interfaces:**
- Consumes: `GET/POST /api/settings`, `GET /api/wardrobe`, `POST /api/questions`, `POST /api/outfits`, `POST /api/select`, `GET /api/history` (Tasks 7-9)

- [ ] **Step 1: Write `frontend/index.html`**

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Outfit Planner</title>
  <link rel="stylesheet" href="/styles.css" />
</head>
<body>
  <header>
    <h1>Outfit Planner</h1>
    <nav>
      <button id="nav-plan" class="nav-link active">Plan an outfit</button>
      <button id="nav-history" class="nav-link">History</button>
    </nav>
  </header>
  <main id="app"></main>
  <script src="/app.js"></script>
</body>
</html>
```

- [ ] **Step 2: Write `frontend/styles.css`**

```css
:root {
  color-scheme: light dark;
  --border: #ccc;
  --accent: #2a5d9f;
}

body {
  font-family: -apple-system, "Segoe UI", sans-serif;
  margin: 0;
  padding: 0 1.5rem 3rem;
  max-width: 900px;
  margin-inline: auto;
}

header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1rem 0;
  border-bottom: 1px solid var(--border);
}

nav button {
  margin-left: 0.5rem;
}

.nav-link {
  background: none;
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 0.4rem 0.8rem;
  cursor: pointer;
}

.nav-link.active {
  background: var(--accent);
  color: white;
  border-color: var(--accent);
}

textarea, input[type="text"], input[type="date"] {
  width: 100%;
  box-sizing: border-box;
  padding: 0.5rem;
  margin: 0.3rem 0 0.8rem;
  border: 1px solid var(--border);
  border-radius: 6px;
  font: inherit;
}

button.primary {
  background: var(--accent);
  color: white;
  border: none;
  border-radius: 6px;
  padding: 0.6rem 1.2rem;
  font-size: 1rem;
  cursor: pointer;
}

.field label {
  font-weight: 600;
  display: block;
}

.banner {
  padding: 0.75rem 1rem;
  border-radius: 6px;
  margin-bottom: 1rem;
}

.banner.error {
  background: #fde2e2;
  color: #8a1f1f;
}

.banner.warning {
  background: #fff3cd;
  color: #7a5b00;
}

.carousel {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.carousel-card {
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 1rem;
  flex: 1;
}

.carousel-photos {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.carousel-photos img {
  width: 140px;
  height: 180px;
  object-fit: cover;
  border-radius: 6px;
}

.carousel-dots {
  text-align: center;
  margin-top: 0.5rem;
}

.history-entry {
  border-bottom: 1px solid var(--border);
  padding: 0.75rem 0;
}
```

- [ ] **Step 3: Write `frontend/app.js`**

```javascript
const app = document.getElementById("app");
const navPlan = document.getElementById("nav-plan");
const navHistory = document.getElementById("nav-history");

const state = {
  wardrobeById: new Map(),
  scenario: "",
  questionsResult: null,
  outfitsResult: null,
  carouselIndex: 0,
};

async function fetchJSON(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Request to ${url} failed (${response.status})`);
  }
  if (response.status === 204) return null;
  return response.json();
}

function setActiveNav(button) {
  [navPlan, navHistory].forEach((b) => b.classList.toggle("active", b === button));
}

function renderError(message) {
  app.innerHTML = "";
  const banner = document.createElement("div");
  banner.className = "banner error";
  banner.textContent = message;
  app.appendChild(banner);
  const retry = document.createElement("button");
  retry.className = "primary";
  retry.textContent = "Back to start";
  retry.onclick = renderPlanScreen;
  app.appendChild(retry);
}

async function ensureWardrobeLoaded() {
  if (state.wardrobeById.size === 0) {
    const items = await fetchJSON("/api/wardrobe");
    items.forEach((item) => state.wardrobeById.set(item.id, item));
  }
}

async function renderPlanScreen() {
  setActiveNav(navPlan);
  app.innerHTML = "";

  const settings = await fetchJSON("/api/settings");
  if (!settings) {
    renderHomeLocationForm();
    return;
  }
  renderScenarioForm();
}

function renderHomeLocationForm() {
  app.innerHTML = "";
  const heading = document.createElement("p");
  heading.textContent = "First, what's your home base? This is used for day-to-day weather.";
  const input = document.createElement("input");
  input.type = "text";
  input.placeholder = "City, State";
  const button = document.createElement("button");
  button.className = "primary";
  button.textContent = "Save";
  button.onclick = async () => {
    try {
      await fetchJSON("/api/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ home_location: input.value }),
      });
      renderScenarioForm();
    } catch (error) {
      renderError(error.message);
    }
  };
  app.append(heading, input, button);
}

function renderScenarioForm() {
  app.innerHTML = "";
  const label = document.createElement("label");
  label.textContent = "Describe the scenario";
  const textarea = document.createElement("textarea");
  textarea.rows = 3;
  textarea.placeholder = "e.g. a 3-day work trip to Chicago next week, or just a casual Tuesday at home";
  const button = document.createElement("button");
  button.className = "primary";
  button.textContent = "Continue";
  button.onclick = async () => {
    state.scenario = textarea.value;
    button.disabled = true;
    button.textContent = "Thinking…";
    try {
      const result = await fetchJSON("/api/questions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scenario: state.scenario }),
      });
      state.questionsResult = result;
      if (result.questions.length === 0 && !result.needs_weather) {
        await submitOutfitsRequest([]);
      } else {
        renderQuestionsForm(result);
      }
    } catch (error) {
      renderError(error.message);
    }
  };
  app.append(label, textarea, button);
}

function renderQuestionsForm(result) {
  app.innerHTML = "";
  const fields = [];

  if (result.needs_weather) {
    fields.push({ key: "location", label: result.location_prompt || "Where?", type: "text" });
    fields.push({ key: "date_start", label: `${result.date_prompt || "Which dates?"} (start)`, type: "date" });
    fields.push({ key: "date_end", label: `${result.date_prompt || "Which dates?"} (end)`, type: "date" });
  }
  result.questions.forEach((question, index) => {
    fields.push({ key: `q${index}`, label: question, type: "text" });
  });

  const inputs = {};
  fields.forEach((field) => {
    const wrapper = document.createElement("div");
    wrapper.className = "field";
    const label = document.createElement("label");
    label.textContent = field.label;
    const input = document.createElement("input");
    input.type = field.type;
    wrapper.append(label, input);
    app.appendChild(wrapper);
    inputs[field.key] = input;
  });

  const button = document.createElement("button");
  button.className = "primary";
  button.textContent = "Get outfit ideas";
  button.onclick = async () => {
    button.disabled = true;
    button.textContent = "Thinking…";
    const qna = result.questions.map((question, index) => ({
      question,
      answer: inputs[`q${index}`].value,
    }));
    const extra = result.needs_weather
      ? {
          needs_weather: true,
          location: inputs.location.value,
          date_start: inputs.date_start.value,
          date_end: inputs.date_end.value,
        }
      : { needs_weather: false };
    try {
      await submitOutfitsRequest(qna, extra);
    } catch (error) {
      renderError(error.message);
    }
  };
  app.appendChild(button);
}

async function submitOutfitsRequest(qna, extra = { needs_weather: false }) {
  await ensureWardrobeLoaded();
  const result = await fetchJSON("/api/outfits", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scenario: state.scenario, qna, ...extra }),
  });
  state.outfitsResult = { ...result, qna };
  state.carouselIndex = 0;
  renderCarousel();
}

function renderWeatherBanner(weather) {
  if (!weather) return null;
  if (weather.error) {
    const banner = document.createElement("div");
    banner.className = "banner warning";
    banner.textContent = `Couldn't fetch weather: ${weather.error}. Suggestions below don't account for it.`;
    return banner;
  }
  const banner = document.createElement("div");
  banner.className = "banner";
  const label = weather.kind === "forecast" ? "Forecast" : "Typical (historical average)";
  const days = weather.days
    .map((day) => `${day.date}: ${Math.round(day.temp_max)}°/${Math.round(day.temp_min)}°F, ${day.precipitation_probability}% precip`)
    .join(" · ");
  banner.textContent = `${label} — ${days}`;
  return banner;
}

function renderCarousel() {
  app.innerHTML = "";
  const { weather, options, qna } = state.outfitsResult;

  const weatherBanner = renderWeatherBanner(weather);
  if (weatherBanner) app.appendChild(weatherBanner);

  const option = options[state.carouselIndex];
  const card = document.createElement("div");
  card.className = "carousel-card";

  const photos = document.createElement("div");
  photos.className = "carousel-photos";
  option.items.forEach((itemId) => {
    const item = state.wardrobeById.get(itemId);
    if (!item) return;
    const img = document.createElement("img");
    img.src = `/${item.images.worn || item.images.hang}`;
    img.alt = `${item.category} (${item.color || "unknown color"})`;
    photos.appendChild(img);
  });
  card.appendChild(photos);

  if (option.generic_items.length > 0) {
    const list = document.createElement("ul");
    option.generic_items.forEach((text) => {
      const li = document.createElement("li");
      li.textContent = text;
      list.appendChild(li);
    });
    card.appendChild(list);
  }

  const rationale = document.createElement("p");
  rationale.textContent = option.rationale;
  card.appendChild(rationale);

  if (option.occasion_fit) {
    const occasion = document.createElement("p");
    occasion.textContent = `Occasion fit: ${option.occasion_fit}`;
    card.appendChild(occasion);
  }
  if (option.weather_fit) {
    const weatherFit = document.createElement("p");
    weatherFit.textContent = `Weather fit: ${option.weather_fit}`;
    card.appendChild(weatherFit);
  }

  const chooseButton = document.createElement("button");
  chooseButton.className = "primary";
  chooseButton.textContent = "Choose this outfit";
  chooseButton.onclick = () => selectOption(option.id, qna, weather, options);
  card.appendChild(chooseButton);

  const nav = document.createElement("div");
  nav.className = "carousel";
  const prev = document.createElement("button");
  prev.textContent = "← Prev";
  prev.disabled = state.carouselIndex === 0;
  prev.onclick = () => {
    state.carouselIndex -= 1;
    renderCarousel();
  };
  const next = document.createElement("button");
  next.textContent = "Next →";
  next.disabled = state.carouselIndex === options.length - 1;
  next.onclick = () => {
    state.carouselIndex += 1;
    renderCarousel();
  };
  nav.append(prev, card, next);
  app.appendChild(nav);

  const dots = document.createElement("div");
  dots.className = "carousel-dots";
  dots.textContent = options.map((_, i) => (i === state.carouselIndex ? "●" : "○")).join(" ");
  app.appendChild(dots);

  const noneButton = document.createElement("button");
  noneButton.textContent = "None of these fit";
  noneButton.onclick = () => renderRejectForm(qna, weather, options);
  app.appendChild(noneButton);
}

function renderRejectForm(qna, weather, options) {
  const wrapper = document.createElement("div");
  const label = document.createElement("label");
  label.textContent = "Optional: what didn't work?";
  const textarea = document.createElement("textarea");
  textarea.rows = 2;
  const button = document.createElement("button");
  button.className = "primary";
  button.textContent = "Submit";
  button.onclick = () => selectOption(null, qna, weather, options, textarea.value);
  wrapper.append(label, textarea, button);
  app.appendChild(wrapper);
}

async function selectOption(selectedOptionId, qna, weather, options, note) {
  try {
    await fetchJSON("/api/select", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        scenario: state.scenario,
        qna,
        weather,
        options,
        selected_option_id: selectedOptionId,
        note: note || null,
      }),
    });
    app.innerHTML = "";
    const confirmation = document.createElement("p");
    confirmation.textContent = "Saved. Ready for another scenario whenever you are.";
    const button = document.createElement("button");
    button.className = "primary";
    button.textContent = "Plan another outfit";
    button.onclick = renderPlanScreen;
    app.append(confirmation, button);
  } catch (error) {
    renderError(error.message);
  }
}

async function renderHistoryScreen() {
  setActiveNav(navHistory);
  app.innerHTML = "";
  try {
    const entries = await fetchJSON("/api/history");
    if (entries.length === 0) {
      app.textContent = "No history yet.";
      return;
    }
    entries.forEach((entry) => {
      const row = document.createElement("div");
      row.className = "history-entry";
      const chosen = entry.options.find((o) => o.id === entry.selected_option_id);
      row.innerHTML = `<strong>${entry.scenario}</strong><br>${new Date(entry.timestamp).toLocaleString()}<br>${
        chosen ? `Chose: ${chosen.rationale}` : "No option chosen" + (entry.note ? ` — ${entry.note}` : "")
      }`;
      app.appendChild(row);
    });
  } catch (error) {
    renderError(error.message);
  }
}

navPlan.onclick = renderPlanScreen;
navHistory.onclick = renderHistoryScreen;

renderPlanScreen();
```

- [ ] **Step 4: Manually verify in a browser**

Run: `source .venv/bin/activate && uvicorn backend.main:app --reload`
Open `http://127.0.0.1:8000/` and confirm:
- First run shows the home-location prompt; saving it moves to the scenario box.
- A day-to-day scenario (e.g. "casual day running errands") returns straight to a 3-card carousel with no question form, using the saved location's weather.
- A trip scenario (e.g. "3-day business trip") shows a question form including location/date fields, then a carousel with a forecast or typical-weather banner.
- Choosing a card or clicking "None of these fit" saves and returns to the plan screen; the History tab shows the saved entry.

Expected: All four behaviors work as described, with real wardrobe photos rendered in the cards.

- [ ] **Step 5: Commit**

```bash
git add frontend
git commit -m "feat: build frontend UI for scenario planning and outfit carousel"
```

---

## Task 11: README with cross-platform setup

**Files:**
- Create: `README.md`

- [ ] **Step 1: Write `README.md`**

```markdown
# Outfit Planner

A local-only web app that suggests outfits from your real, cataloged
wardrobe. Describe a scenario, answer a few clarifying questions if asked,
and pick from 3 outfit options built from your own wardrobe photos. Uses
the local Claude Code CLI for reasoning (no API key) and Open-Meteo for
weather.

## Requirements

- Python 3.10+
- The `claude` CLI installed and logged in (`claude` should work from a
  normal terminal on this machine — this app shells out to it)
- Internet access for Open-Meteo weather lookups (falls back gracefully
  if unavailable)

## Setup — macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Setup — Windows (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run (both platforms)

```bash
uvicorn backend.main:app --reload
```

Open `http://127.0.0.1:8000/` in a browser.

## Tests

```bash
pytest -v
```

## Moving this to another machine

This project is copied directly (zip/drive), not cloned via git remote.
When moving to a new machine:

1. Copy the whole `wardrobe_app` folder, **except** `.venv/` (it's
   platform-specific — recreate it fresh with the setup steps above).
2. `data/wardrobe.json` and the wardrobe photos come along with the copy
   and need no changes.
3. `data/history.json` and `data/settings.json` (if present) come along
   too — your saved home location and past choices carry over.
4. On the new machine, make sure `claude` is installed and you're logged
   in there — the CLI login is per-machine and isn't part of the copy.

## Troubleshooting

- **"Failed to authenticate: OAuth session expired and could not be
  refreshed"** (or any Claude CLI auth error): run `claude` interactively
  in a plain terminal once to refresh the login, then retry. This also
  happens if you try to run `claude` from *inside* another Claude Code
  session — always run this app from a normal terminal, not from within
  an active Claude session.
- **Weather banner shows a warning instead of a forecast:** Open-Meteo
  couldn't resolve the location or was unreachable; outfit suggestions
  still work, just without weather context.
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: add README with cross-platform setup and troubleshooting"
```

---

## Task 12: Manual end-to-end verification pass

**Files:** none (verification only)

- [ ] **Step 1: Run the full automated test suite**

Run: `pytest -v`
Expected: All tests pass, no warnings about missing fixtures.

- [ ] **Step 2: Day-to-day scenario walkthrough**

Start the server (`uvicorn backend.main:app --reload`), and with a home
location already saved, submit a scenario like "regular Tuesday at the
office." Confirm: 0 or few questions asked, a weather banner appears using
the saved home location, 3 outfit cards render with real photos, and
choosing one appears in the History tab afterward.

- [ ] **Step 3: Trip scenario walkthrough**

Submit a scenario like "3-day work trip to Chicago starting next Monday."
Confirm: the question form includes a location field and two date fields,
the returned weather banner is labeled "Forecast" (dates within ~15 days)
or "Typical (historical average)" (further out), and the 3 outfit cards
account for the weather in their rationale text.

- [ ] **Step 4: Error-path check**

Temporarily disconnect from the internet (or point to an invalid
location) and submit a trip scenario. Confirm the app shows a weather
warning banner rather than failing outright, and outfit suggestions still
render.

- [ ] **Step 5: Record the verification**

```bash
git commit --allow-empty -m "test: manual end-to-end verification pass complete"
```
