# python tests/profile_test.py   (needs Ollama; never touches your real profile)
import os
import sys

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src", "faust_assistant"))

from user_profile import apply_changes, suggest_changes


def saved(*facts):
    return [{"fact": f, "date": "2026-01-01", "quote": ""} for f in facts]


# (saved facts, what was said, words the result must contain, words it must not, facts expected)
CASES = [
    (saved(), ["I'm studying computer science at uni."], ["computer science"], [], 1),
    (saved(), ["I really love horror games."], ["horror"], [], 1),
    (saved("Likes tea"), ["I've started liking coffee as well."], ["tea", "coffee"], [], 2),
    (saved("Studies physics"), ["I've switched from physics to computer science."], ["computer"], ["studies physics"], 1),
    (saved("Plays chess"), ["I don't play chess anymore."], [], ["plays chess"], 0),
    (saved("Likes chess"), ["No, that's wrong, I don't like chess."], [], ["likes chess"], 0),
    (saved("Likes tea"), ["I love tea, honestly."], ["tea"], [], 1),
    (saved(), ["I'm so tired today."], [], ["tired"], 0),
    (saved(), ["I could eat a horse."], [], ["horse"], 0),
    (saved(), ["My friend Sam loves horror films."], [], ["likes horror", "loves horror"], None),
    (saved(), ["How long does rice keep in the fridge?"], [], ["rice"], 0),
    (saved(), ["Can you tell me about black holes?"], [], ["black hole"], 0),
    (saved("Likes tea"), ["What's the weather tomorrow?", "Thanks."], ["tea"], ["weather"], 1),
    (saved(), ["Oh sure, I just adore Mondays."], [], ["monday"], 0),
]

passed = 0
for facts, lines, wanted, unwanted, count in CASES:
    changes = suggest_changes(lines, facts)
    result, _ = apply_changes(facts, changes, lines, "2026-12-23")
    text = " ".join(f["fact"] for f in result).lower()
    ok = (all(w in text for w in wanted) and not any(u in text for u in unwanted)
          and (count is None or len(result) == count))
    passed += ok
    print(f"[{'PASS' if ok else 'FAIL'}] {lines[0]!r:55} -> {[f['fact'] for f in result]}")
print(f"\n{passed}/{len(CASES)}")
