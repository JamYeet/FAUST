# python tests/session_test.py [file]   (default: tests/sessions.txt; keep real sessions in logs/)
import os
import sys

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src", "faust_assistant"))

from addressee import REPLY_AT, addressed_confidence

TARGET = {5: 0.95, 4: 0.75, 3: 0.50, 2: 0.25, 1: 0.05}
CONTEXT_LINES = 10


def load(path):
    """[(session name, [(grade, gap, speaker, text), ...]), ...]; grade is None if not filled in."""
    sessions = []
    with open(path, encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if line.startswith("=="):
                sessions.append((line.strip("= "), []))
            elif line and not line.startswith("#"):
                grade, gap, speaker, text = (part.strip() for part in line.split("|", 3))
                sessions[-1][1].append((int(grade) if grade in TARGET_KEYS else None, float(gap), speaker, text))
    return sessions


TARGET_KEYS = {str(grade) for grade in TARGET}


def replay(lines):
    """Yield (text, context, seconds_since_reply, grade), with the context showing what should have happened."""
    transcript, now, last_reply, answered = [], 0.0, None, False
    for i, (grade, gap, speaker, text) in enumerate(lines):
        now += gap
        if speaker == "faust":
            if answered:
                transcript.append({"speaker": "faust", "text": text, "addressed": None})
                last_reply = now
            continue
        since = None if last_reply is None else now - last_reply
        yield text, transcript[-CONTEXT_LINES:], since, grade
        scripted_reply = i + 1 < len(lines) and lines[i + 1][2] == "faust"
        answered = grade >= 4 or (grade == 3 and scripted_reply)
        transcript.append({"speaker": "user", "text": text, "addressed": answered})


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "sessions.txt")
    sessions = load(path)
    ungraded = sum(grade is None for _, lines in sessions for grade, _, speaker, _ in lines if speaker == "user")
    if ungraded:
        sys.exit(f"{ungraded} lines still need a grade in {path}")

    everything = []
    for name, lines in sessions:
        print(f"\n== {name}")
        for text, context, since, grade in replay(lines):
            conf = addressed_confidence(text, context, since)
            everything.append((grade, conf))
            if grade != 3 and (grade >= 4) != (conf >= REPLY_AT):
                print(f"  [{'MISS' if grade >= 4 else 'FALSE ALARM'}] {text!r} grade {grade} -> {conf:.2f}")

    clear = [(g, c) for g, c in everything if g != 3]
    print(f"\nRight action on clear cases: {sum((g >= 4) == (c >= REPLY_AT) for g, c in clear)}/{len(clear)}")
    print(f"  false alarms {sum(g <= 2 and c >= REPLY_AT for g, c in clear)}")
    print(f"  misses       {sum(g >= 4 and c < REPLY_AT for g, c in clear)}")
    print(f"Brier score: {sum((c - TARGET[g]) ** 2 for g, c in everything) / len(everything):.3f}")


if __name__ == "__main__":
    main()
