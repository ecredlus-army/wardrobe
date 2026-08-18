import json
from collections import Counter
from pathlib import Path

# Fields the user can edit from the wardrobe browser. Deliberately excludes id,
# images, and original_files -- those are structural identifiers/file
# references, not catalog metadata, and must never be overwritten via an update.
EDITABLE_FIELDS = {
    "category",
    "brand",
    "color",
    "closure",
    "pockets",
    "lining",
    "size",
    "fabric",
    "style_code",
    "season_code",
    "fit_notes",
    "flags",
    "dry_clean_only",
}


def load_wardrobe(path: Path) -> list[dict]:
    return json.loads(path.read_text())


def category_summary(items: list[dict]) -> str:
    counts = Counter(item["category"] for item in items)
    return ", ".join(f"{count} {category}" for category, count in sorted(counts.items()))


def update_item(path: Path, item_id: int, updates: dict) -> dict | None:
    items = load_wardrobe(path)
    for item in items:
        if item["id"] == item_id:
            for key, value in updates.items():
                if key in EDITABLE_FIELDS:
                    item[key] = value
            path.write_text(json.dumps(items, indent=2))
            return item
    return None
