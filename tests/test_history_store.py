from backend.history_store import append_history, load_history, recent_history_summary, set_favorite


def test_load_history_returns_empty_list_when_missing(tmp_path):
    assert load_history(tmp_path / "history.json") == []


def test_append_history_creates_and_grows_file(tmp_path):
    path = tmp_path / "nested" / "history.json"

    append_history(path, {"scenario": "first"})
    append_history(path, {"scenario": "second"})

    history = load_history(path)
    assert [entry["scenario"] for entry in history] == ["first", "second"]


def test_recent_history_summary_empty():
    assert recent_history_summary([]) == "(no past choices yet)"


def test_recent_history_summary_reports_chosen_and_skipped_entries():
    history = [
        {
            "scenario": "work meeting",
            "options": [{"id": 1, "rationale": "polished and professional"}],
            "selected_option_id": 1,
        },
        {"scenario": "weekend errands", "options": [{"id": 5, "rationale": "casual"}], "selected_option_id": None},
    ]

    summary = recent_history_summary(history)

    assert "work meeting" in summary
    assert "polished and professional" in summary
    assert "none of the options were chosen" in summary


def test_recent_history_summary_respects_limit():
    history = [{"scenario": str(i), "options": [], "selected_option_id": None} for i in range(20)]

    summary = recent_history_summary(history, limit=3)

    assert summary.count("Scenario:") == 3
    assert "'19'" in summary


def test_set_favorite_updates_matching_entry_and_persists(tmp_path):
    path = tmp_path / "history.json"
    append_history(path, {"id": "a1", "scenario": "first"})
    append_history(path, {"id": "b2", "scenario": "second"})

    updated = set_favorite(path, "b2", True)

    assert updated == {"id": "b2", "scenario": "second", "favorite": True}
    assert load_history(path)[1]["favorite"] is True
    assert "favorite" not in load_history(path)[0]


def test_set_favorite_can_unset(tmp_path):
    path = tmp_path / "history.json"
    append_history(path, {"id": "a1", "scenario": "first"})
    set_favorite(path, "a1", True)

    updated = set_favorite(path, "a1", False)

    assert updated["favorite"] is False
    assert load_history(path)[0]["favorite"] is False


def test_set_favorite_returns_none_when_id_not_found(tmp_path):
    path = tmp_path / "history.json"
    append_history(path, {"id": "a1", "scenario": "first"})

    assert set_favorite(path, "does-not-exist", True) is None
