from backend.history_store import append_history, load_history, recent_history_summary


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
