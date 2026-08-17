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
