import json

from backend.wardrobe_store import category_summary, load_wardrobe, update_item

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


def test_update_item_applies_editable_fields_and_persists(tmp_path):
    path = tmp_path / "wardrobe.json"
    path.write_text(json.dumps(SAMPLE))

    updated = update_item(path, 2, {"color": "Charcoal", "brand": "Ann Taylor"})

    assert updated == {"id": 2, "category": "Blazer", "color": "Charcoal", "brand": "Ann Taylor"}
    # Persisted to disk, not just the in-memory return value.
    reloaded = load_wardrobe(path)
    assert reloaded[1]["color"] == "Charcoal"
    assert reloaded[1]["brand"] == "Ann Taylor"
    # Untouched items are unaffected.
    assert reloaded[0] == SAMPLE[0]


def test_update_item_ignores_non_editable_fields(tmp_path):
    path = tmp_path / "wardrobe.json"
    path.write_text(json.dumps(SAMPLE))

    updated = update_item(path, 1, {"id": 999, "images": {"worn": "hacked.jpg"}, "color": "Navy"})

    assert updated["id"] == 1
    assert "images" not in updated
    assert updated["color"] == "Navy"


def test_update_item_returns_none_when_id_not_found(tmp_path):
    path = tmp_path / "wardrobe.json"
    path.write_text(json.dumps(SAMPLE))

    assert update_item(path, 999, {"color": "Navy"}) is None


def test_update_item_accepts_dry_clean_only_boolean(tmp_path):
    path = tmp_path / "wardrobe.json"
    path.write_text(json.dumps(SAMPLE))

    updated = update_item(path, 1, {"dry_clean_only": True})

    assert updated["dry_clean_only"] is True
    assert load_wardrobe(path)[0]["dry_clean_only"] is True
