import json
from collections import Counter
from pathlib import Path


def load_wardrobe(path: Path) -> list[dict]:
    return json.loads(path.read_text())


def category_summary(items: list[dict]) -> str:
    counts = Counter(item["category"] for item in items)
    return ", ".join(f"{count} {category}" for category, count in sorted(counts.items()))
