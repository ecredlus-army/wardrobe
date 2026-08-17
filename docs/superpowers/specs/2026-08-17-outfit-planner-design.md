# Outfit & Pack-List Planner — Design

Date: 2026-08-17
Status: Approved for planning

## Purpose

A local-only web app that helps pick outfits (and pack lists for trips) from
a real, already-cataloged wardrobe. The user describes a scenario in a
prompt box; the app asks up to a handful of clarifying questions, pulls
weather for trips/events, and returns three outfit options built from real
wardrobe photos. Selections are saved to a local history file that is fed
back into future prompts, so suggestions adapt to the user's actual choices
over time (in-context personalization, not model fine-tuning).

This is explicitly a thin wrapper: all reasoning is delegated to the local
Claude Code CLI (the user's existing logged-in account, no API key). The
design should make it easy to later swap `claude_client.py` for a Bedrock
call without touching the rest of the app.

## Non-goals

- No AI-generated images. Every visual is a real photo from `images/`.
- No accounts/auth — single implicit local user.
- No fine-tuning or embeddings-based learning — history is read back as
  plain context in the prompt.
- No mobile app / deployment packaging. Runs via `uvicorn` on localhost.

## Existing data (already present, read-only)

- `data/wardrobe.json` — 22 cataloged items (blazers, pants, blouses, a top,
  a t-shirt), each with `category`, `brand`, `color`, fit/fabric notes, and
  `images: {hang, tag, worn}` paths (already-converted JPGs).
- `original/*.heic` — source photos, unused by the app (JPGs already exist).
- `data/wardrobe_inventory.xlsx` — not used by the app; JSON is the source
  of truth.

## Architecture

Single FastAPI process serves both the JSON API and the static frontend.
No database — small JSON files under `data/`, consistent with the existing
`wardrobe.json` pattern.

```
wardrobe_app/
  backend/
    main.py             FastAPI app, route handlers, static file mounting
    claude_client.py    Builds prompts, shells out to `claude -p`, validates JSON output
    weather.py          Open-Meteo geocoding + forecast + historical-average fallback
    wardrobe_store.py   Loads/queries data/wardrobe.json
    history_store.py    Reads/appends data/history.json
    settings_store.py   Reads/writes data/settings.json
    schemas.py          JSON Schemas passed via --json-schema, shared with parsing
  frontend/
    index.html          Scenario input, dynamic Q&A form, carousel, history view
    styles.css
    app.js               Fetch calls to the API, carousel rendering/navigation
  data/
    wardrobe.json        existing
    wardrobe_inventory.xlsx  existing, unused
    history.json          created on first outfit selection
    settings.json          created on first home-location save
  images/, original/, photos/   existing, unchanged
  docs/superpowers/specs/       this file
  README.md              how to install deps and run locally
```

## Claude CLI integration

`claude_client.py` wraps calls of the form:

```
claude -p "<prompt>" --output-format json --json-schema '<schema>' --allowedTools ""
```

- `--json-schema` forces the model's reply into the shape the backend
  expects (list of questions, or list of 3 outfit options) — no fragile
  text/markdown parsing.
- `--allowedTools ""` — these are pure text-reasoning calls; no file or
  bash access needed.
- On a non-zero exit, timeout, or a response that fails schema validation,
  retry once; if it fails again, surface a clear error to the frontend
  rather than guessing.
- Model is configurable (default: inherit the CLI's default model) via an
  optional `CLAUDE_MODEL` env var, so it's easy to pin a specific model
  later.

Two schemas:

1. **Clarifying questions** — `{questions: string[] (0-4 items), is_trip_like: boolean}`
2. **Outfit options** — `{options: [{id, items: number[] (wardrobe ids), generic_items: string[], rationale: string, weather_fit: string|null, occasion_fit: string}] (exactly 3 items)}`

## API

- `GET /api/settings` → `{home_location, lat, lon} | null`
- `POST /api/settings` `{home_location}` → geocodes via Open-Meteo, stores
  lat/lon, returns saved settings
- `POST /api/questions` `{scenario}` → calls Claude with the scenario +
  wardrobe category summary + trimmed recent history (last ~15 entries);
  returns `{questions: string[], is_trip_like: boolean}`
- `POST /api/outfits` `{scenario, qna: [{question, answer}]}` → if
  trip-like or a place is mentioned in the answers, resolves weather
  (forecast if within ~16 days, otherwise historical same-week average,
  clearly labeled "typical" not "forecast"); calls Claude with full
  context (scenario + qna + weather + full wardrobe items + recent
  history) for exactly 3 outfit options; returns
  `{weather: {...} | null, options: [...]}`
- `POST /api/select` `{scenario, qna, weather, options, selected_option_id | null, note?}`
  → appends a full record to `data/history.json`
- `GET /api/history` → past entries, most recent first

## Data flow

1. User types a scenario → `POST /api/questions`. Day-to-day scenarios with
   a saved home location often get back 0 questions; trip/event scenarios
   typically get 1-4 (e.g. destination + dates, formality, indoor/outdoor).
2. Frontend renders any questions as a single short form (skipped entirely
   if empty); user answers once and submits → `POST /api/outfits`.
3. Backend resolves weather if needed, calls Claude for 3 outfit options.
4. Carousel shows 3 cards, each with the real `worn` (fallback `hang`)
   photos for the chosen wardrobe items, any generic (uncataloged) item
   suggestions as text, and the rationale/weather/occasion notes.
5. User picks one card (or "none of these" with an optional free-text
   note) → `POST /api/select`, appended to history.
6. A history view lists past scenarios and choices. That same history is
   what steps 1 and 3 read back as context on future runs — the
   "learning" is in-context personalization, not a training pipeline.

Home location: on first run (no `data/settings.json`), the frontend shows a
one-time "What's your home base?" prompt before the main scenario box.
Saved location is reused for day-to-day weather; trip scenarios can
override it via the clarifying-question answers.

## Error handling

- Claude CLI failure or schema-invalid output → one retry, then a visible
  error banner with a retry button; never render an empty/silent carousel.
- Weather lookup failure (geocoding miss, Open-Meteo unreachable) →
  proceed without weather, flag it in the UI ("couldn't fetch weather for
  X — suggestions don't account for it").
- Wardrobe gaps (no shoes/outerwear cataloged, etc.) → Claude fills gaps
  with generic text suggestions (confirmed scope: real items + generic
  suggestions).

## Testing

Pytest unit tests:
- `wardrobe_store` — loading and category/id lookups
- `weather` — geocoding, forecast, and historical-average logic (HTTP
  mocked)
- `history_store` — read/append round-trip
- `claude_client` — prompt construction and JSON-schema response parsing
  (subprocess mocked)

Manual end-to-end pass through the running app: one day-to-day scenario
(no weather expected) and one trip scenario (weather path exercised).

## Cross-platform (macOS + Windows)

The app must run unmodified on both, since the whole `wardrobe_app` folder
gets copied to a Windows laptop later (direct copy — zip/drive, not git
clone; one machine runs it at a time, data folder travels with it).

- `claude_client.py` invokes the CLI via `subprocess.run([...])` with an
  argument list (never `shell=True`, never a hand-built shell string) — this
  sidesteps bash-vs-cmd/PowerShell quoting differences entirely.
- All filesystem paths use `pathlib.Path`, built from the app's own base
  directory — no hardcoded `/`-style paths, no assumptions about the OS
  path separator.
- Images are served through FastAPI's `StaticFiles` mount, so the frontend
  only ever addresses them as URL paths (`/images/item01_worn.jpg`), which
  are forward-slash by spec regardless of host OS — the existing
  forward-slash paths in `wardrobe.json` need no conversion.
- Each machine needs its own independent install: Python 3.10+, the
  `claude` CLI on PATH, and its own Claude Code login. The local CLI
  session is per-machine and is not part of what gets copied.
- `.venv/` (or `venv/`) is platform-specific and must NOT be copied to
  Windows — recreate it there from `requirements.txt`. Already covered by
  `.gitignore`; call this out explicitly in the README's transfer note.
- `README.md` gives setup steps for both platforms side by side (macOS:
  `python3 -m venv .venv && source .venv/bin/activate`; Windows:
  `python -m venv .venv` then `.venv\Scripts\activate`), converging on the
  same `pip install -r requirements.txt` and
  `uvicorn backend.main:app --reload` commands.

## Version control

Project is a git repo (`git init` in `wardrobe_app/`) for local history
only — no remote, since the transfer to the Windows laptop is a direct
folder copy rather than a clone/pull. `data/history.json` and
`data/settings.json` are gitignored (personal, machine-generated, and
confirmed to travel with the folder copy regardless); `data/wardrobe.json`
and the wardrobe photos remain tracked as the source inventory.
