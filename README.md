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
