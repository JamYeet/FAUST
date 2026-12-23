#
#   python tests/judge_log_to_case.py            list the latest session, flagging likely mistakes
#   python tests/judge_log_to_case.py 12 5       print decision 12 as a test case with grade 5
#   add --log logs/judge_<date>.jsonl to use an older session
#
# The printed case includes your real speech, so only copy the ones you're happy to commit.
import glob
import json
import os
import pprint
import sys

LOG_DIR = os.path.join(os.path.dirname(__file__), "..", "logs")
FOLLOW_UP_S = 20
STOPPED_S = 30


def latest_log():
    logs = sorted(glob.glob(os.path.join(LOG_DIR, "judge_*.jsonl")))
    if not logs:
        sys.exit("No judge logs yet. Run FAUST and talk to her first.")
    return logs[-1]


def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def repeats(first, second):
    """True if one line is basically a repeat of the other ("So who made YouTube?" / "Who made YouTube?")."""
    a, b = (t.strip(" ?.!,").lower() for t in (first, second))
    return len(min(a, b, key=len)) >= 6 and (a in b or b in a)


def flags(entries, i):
    """Hints that decision i was wrong, from what happened right after it."""
    entry, hints = entries[i], []
    for later in entries[i + 1:]:
        gap = later["time"] - entry["time"]
        if entry["decision"] == "NO" and gap <= FOLLOW_UP_S and later["source"] != "interrupted":
            if later["source"] == "orb" or "faust" in later["text"].lower() or repeats(entry["text"], later["text"]):
                hints.append("possible miss: you repeated it, said her name, or clicked the orb")
                break
        if entry["decision"] in ("YES", "WAIT") and later["source"] == "interrupted" and gap <= STOPPED_S:
            hints.append("possible false alarm: you stopped her reply")
            break
        if gap > max(FOLLOW_UP_S, STOPPED_S):
            break
    return hints


def list_session(entries):
    for i, e in enumerate(entries):
        if e["source"] == "interrupted":
            print(f"      {e['when'][11:]}  (orb click stopped her reply)")
            continue
        since = "-" if e["seconds_since_reply"] is None else f"{e['seconds_since_reply']:.0f}s"
        print(f"{i:4}  {e['when'][11:]}  {e['decision']:5} {e['source']:5} after {since:>5}  {e['text']!r}")
        for hint in flags(entries, i):
            print(f"      ^ {hint}")


def print_case(entry, grade):
    transcript = pprint.pformat(entry["transcript"], width=110, sort_dicts=False)
    transcript = transcript.replace("\n", "\n     ")
    print(f"    # live {entry['when']}: the judge said {entry['decision']}")
    print(f"    ({entry['text']!r},")
    print(f"     {transcript},")
    print(f"     {entry['seconds_since_reply']}, {grade}),")


def main():
    args = sys.argv[1:]
    path = latest_log()
    if "--log" in args:
        path = args[args.index("--log") + 1]
        args = args[:args.index("--log")]
    entries = load(path)
    print(f"{path}\n")

    if not args:
        list_session(entries)
        print("\nTo make a test case: python tests/judge_log_to_case.py <number> <grade 1-5>")
    else:
        index, grade = int(args[0]), int(args[1])
        print_case(entries[index], grade)


if __name__ == "__main__":
    main()
