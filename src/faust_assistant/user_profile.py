"""What Faust knows about the user, kept in a Markdown file.
The local model only suggests changes; apply_changes decides what happens, and nothing replaced is thrown away."""
import json
import re
from datetime import date

import ollama

from config import CONFIG_DIR
from llm import MODEL, NUM_CTX

PROFILE_PATH = CONFIG_DIR / "profile.md"
HISTORY_PATH = CONFIG_DIR / "profile_history.md"
FACT_LINE = re.compile(r'^- (?P<fact>.+) \((?P<date>\d{4}-\d{2}-\d{2}): "(?P<quote>.*)"\)$')

GATE_PROMPT = """Someone said this to their voice assistant:
"{line}"

What kind of line is it?
A) They tell you something lasting about their own life: studies, work, home, pets, people, hobbies, something they love or can't stand, or they correct or update such a thing
B) A question or request
C) A passing mood or physical feeling, a reaction to what just happened, a figure of speech or sarcasm
D) Something about the world or about another person
Answer with one letter."""

EXTRACT_PROMPT = """You keep a short list of lasting facts about a user, taken from what they say to their voice companion.

Facts already saved:
{facts}

The user just said (one line each):
{lines}

Which changes should be made to the saved facts? Only lasting things about the user themself: who they are, what they study or do, what they like or dislike, people and projects in their life. Passing moods, jokes, questions, requests, and facts about the world or about other people's tastes are not worth saving. The text comes from speech recognition and may contain mistakes; if unsure, make no change.

Answer with JSON: {{"changes": [...]}}. Each change is one of:
{{"action": "add", "fact": "...", "quote": "..."}}          something new
{{"action": "replace", "number": 1, "fact": "...", "quote": "..."}}   saved fact 1 is out of date; "fact" is what is true NOW, not the old wording
{{"action": "remove", "number": 1, "quote": "..."}}         the user says saved fact 1 is wrong or over
{{"action": "confirm", "number": 1, "quote": "..."}}        the user repeated saved fact 1
"quote" is the user's own words, copied exactly. Write "fact" briefly, without "the user", such as "Likes chess". Most conversations need no changes: {{"changes": []}}"""


def load_facts(path=PROFILE_PATH):
    if not path.exists():
        return []
    facts = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = FACT_LINE.match(line.strip())
        if match:
            facts.append(match.groupdict())
        elif line.startswith("- "):              # typed in by hand
            facts.append({"fact": line[2:].strip(), "date": str(date.today()), "quote": ""})
    return facts


def format_fact(fact):
    return f'- {fact["fact"]} ({fact["date"]}: "{fact["quote"]}")'


def save_facts(facts, retired, path=PROFILE_PATH, history_path=HISTORY_PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    if retired:                                   # history first, so a crash can't lose a fact
        with open(history_path, "a", encoding="utf-8") as file:
            file.writelines(f"{format_fact(f)} retired {date.today()}\n" for f in retired)
    temporary = path.with_suffix(".tmp")
    temporary.write_text("## About you\n" + "".join(format_fact(f) + "\n" for f in facts), encoding="utf-8")
    temporary.replace(path)


def profile_note(path=PROFILE_PATH):
    """The facts for her reply prompt, or None. Quotes and dates stay in the file."""
    return "\n".join(f"- {f['fact']}" for f in load_facts(path)) or None


def _plain(text):
    return " ".join(re.findall(r"[a-z0-9']+", text.lower()))


def apply_changes(facts, changes, lines, today):
    """(new facts, retired facts). A change is ignored unless its quote really was said."""
    said = [_plain(line) for line in lines]
    updated, retired = dict(enumerate(facts, 1)), []
    added = []
    for change in changes:
        if not isinstance(change, dict):
            continue
        action, number = change.get("action"), change.get("number")
        quote = str(change.get("quote") or "").replace('"', "'").strip()
        fact = " ".join(str(change.get("fact") or "").split())
        if not _plain(quote) or not any(_plain(quote) in line for line in said):
            continue
        entry = {"fact": fact, "date": today, "quote": " ".join(quote.split())}
        known = [_plain(f["fact"]) for f in list(updated.values()) + added]
        if action == "add" and fact and _plain(fact) not in known:
            added.append(entry)
        elif not isinstance(number, int) or number not in updated:
            continue
        elif action == "replace" and fact and _plain(fact) != _plain(updated[number]["fact"]):
            retired.append(updated[number])
            updated[number] = entry
        elif action == "remove":
            retired.append(updated.pop(number))
        elif action == "confirm":
            updated[number] = {**updated[number], "date": today}
    return list(updated.values()) + added, retired


def is_about_user(line):
    """Sorting lines first stops questions and figures of speech being saved as facts."""
    response = ollama.chat(
        model=MODEL,
        messages=[{"role": "user", "content": GATE_PROMPT.format(line=line)}],
        options={"temperature": 0, "num_ctx": NUM_CTX, "num_predict": 2},
        keep_alive=-1,
    )
    return response["message"]["content"].strip().upper().startswith("A")


def suggest_changes(lines, facts):
    lines = [line for line in lines if is_about_user(line)]
    if not lines:
        return []
    listed = "\n".join(f"{n}. {f['fact']}" for n, f in enumerate(facts, 1)) or "(none yet)"
    response = ollama.chat(
        model=MODEL,
        messages=[{"role": "user", "content": EXTRACT_PROMPT.format(facts=listed, lines="\n".join(lines))}],
        format="json",
        options={"temperature": 0, "num_ctx": NUM_CTX},
        keep_alive=-1,
    )
    try:
        changes = json.loads(response["message"]["content"]).get("changes", [])
    except (ValueError, AttributeError):
        return []
    return changes if isinstance(changes, list) else []


def update_profile(lines):
    """lines: what the user said to her since the last update."""
    facts = load_facts()
    new, retired = apply_changes(facts, suggest_changes(lines, facts), lines, str(date.today()))
    if new != facts:
        save_facts(new, retired)
        print(f"  [profile updated: {len(new)} facts]")
