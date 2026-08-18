import json
from pathlib import Path


def load_profiles(path: Path) -> list[dict]:
    """Returns the list of known profiles: [{"id": ..., "name": ...}, ...].

    Returns an empty list if profiles.json doesn't exist -- callers decide
    what "no profiles configured" means for them.
    """
    if not path.exists():
        return []
    return json.loads(path.read_text())


def load_current_profile(path: Path, profiles: list[dict]) -> str:
    """Returns the active profile id.

    Falls back to the first configured profile when current_profile.json
    doesn't exist yet (first run) or names a profile that's no longer in
    `profiles` (e.g. profiles.json was hand-edited) -- never raises for
    either case, since there's always a sensible default as long as at
    least one profile is configured.
    """
    valid_ids = {profile["id"] for profile in profiles}
    if path.exists():
        current = json.loads(path.read_text()).get("profile")
        if current in valid_ids:
            return current
    return profiles[0]["id"] if profiles else ""


def save_current_profile(path: Path, profile_id: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"profile": profile_id}, indent=2))
