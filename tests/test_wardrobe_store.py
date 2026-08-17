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
