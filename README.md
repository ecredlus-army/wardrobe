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
    `claude auth login`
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

This project lives at `https://github.com/ecredlus-army/wardrobe.git`.
When moving to a new machine:

1. Clone the repo: `git clone https://github.com/ecredlus-army/wardrobe.git`.
2. Run the setup steps above (`.venv` is platform-specific and gitignored
   — never carried over, always created fresh on each machine).
3. `data/profiles.json`, each profile's `wardrobe.json`, and the wardrobe
   photos are tracked in git and come along with the clone automatically.
4. **Per-profile `settings.json` (home location), `history.json` (past
   choices/favorites), and `data/current_profile.json` (last-active
   profile) are gitignored on purpose** — they're personal, machine-
   generated data, not source. They will **not** be on the new machine
   after a clone: each profile will see the one-time home-location prompt
   again, and history starts empty there. If you want that continuity
   instead, copy those specific files over from the old machine by hand
   (e.g. via AirDrop/drive) after cloning:
   - `data/current_profile.json`
   - `data/profiles/<name>/settings.json`
   - `data/profiles/<name>/history.json`
5. On the new machine, make sure `claude` is installed and you're logged
   in there — the CLI login is per-machine and isn't part of the repo.
6. Future updates: commit and push from wherever you're actively working,
   `git pull` on the other machine to catch up — no more re-copying the
   whole folder each time.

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
