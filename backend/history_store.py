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
