import os
import sys

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "..", "src", "faust_assistant"))

from user_profile import apply_changes, load_facts, profile_note, save_facts

TEA = {"fact": "Likes tea", "date": "2026-01-01", "quote": "I love tea"}
PHYSICS = {"fact": "Studies physics", "date": "2026-01-01", "quote": "I study physics"}
TODAY = "2026-12-23"


def test_add_keeps_existing_facts():
    change = {"action": "add", "fact": "Likes coffee", "quote": "I like coffee too"}
    facts, retired = apply_changes([TEA], [change], ["Oh, I like coffee too."], TODAY)
    assert [f["fact"] for f in facts] == ["Likes tea", "Likes coffee"] and retired == []


def test_replace_retires_the_old_fact():
    change = {"action": "replace", "number": 1, "fact": "Studies computing", "quote": "I switched to computing"}
    facts, retired = apply_changes([PHYSICS], [change], ["I switched to computing."], TODAY)
    assert facts[0]["fact"] == "Studies computing" and retired == [PHYSICS]


def test_remove():
    change = {"action": "remove", "number": 1, "quote": "I don't study physics"}
    assert apply_changes([PHYSICS], [change], ["No, I don't study physics"], TODAY) == ([], [PHYSICS])


def test_confirm_only_refreshes_the_date():
    change = {"action": "confirm", "number": 1, "quote": "I love tea"}
    facts, _ = apply_changes([TEA], [change], ["I love tea"], TODAY)
    assert facts == [{**TEA, "date": TODAY}]


def test_invented_quote_changes_nothing():
    changes = [{"action": "remove", "number": 1, "quote": "I hate tea"},
               {"action": "add", "fact": "Likes chess", "quote": ""}]
    assert apply_changes([TEA], changes, ["What time is it?"], TODAY) == ([TEA], [])


def test_bad_changes_are_ignored():
    changes = ["nonsense", {"action": "remove", "number": 7, "quote": "I love tea"},
               {"action": "add", "fact": "likes tea", "quote": "I love tea"}]
    assert apply_changes([TEA], changes, ["I love tea"], TODAY) == ([TEA], [])


def test_file_round_trip_and_history(tmp_path):
    path, history = tmp_path / "profile.md", tmp_path / "history.md"
    assert load_facts(path) == [] and profile_note(path) is None
    save_facts([TEA], [PHYSICS], path, history)
    assert load_facts(path) == [TEA]
    assert profile_note(path) == "- Likes tea"
    assert "Studies physics" in history.read_text(encoding="utf-8")
