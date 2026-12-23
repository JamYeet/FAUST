# Does a line she missed earlier make her miss the next one too?
# Same line, same answer from her, with and without the missed lines in the context.
import os
import sys

target_dir = os.path.join(os.path.dirname(__file__), "..", "src", "faust_assistant")
sys.path.append(target_dir)

from addressee import addressed_confidence

# copied from judge_test.py (importing it would run the whole test)
YOUTUBE = [
    {"speaker": "user", "text": "Who made YouTube?", "addressed": True},
    {"speaker": "faust", "text": "YouTube was founded in February 2005 by Steve Chen, Chad Hurley, and Jawed Karim.", "addressed": None},
]

LIVE_22DEC = [
    {"speaker": "user",  "text": "Hi Faust.", "addressed": True},
    {"speaker": "faust", "text": "Hello.", "addressed": None},
    {"speaker": "user",  "text": "What are you doing?", "addressed": True},
    {"speaker": "faust", "text": "I am reviewing a recent article on quantum error correction and noting a few points for later discussion.", "addressed": None},
    {"speaker": "user",  "text": "Okay.", "addressed": True},
    {"speaker": "faust", "text": "Understood. Let me know if you need anything specific.", "addressed": None},
    {"speaker": "user",  "text": "First, how good is a massage after a workout?", "addressed": False},
    {"speaker": "user",  "text": "Faust?", "addressed": True},
    {"speaker": "faust", "text": "A post-workout massage can modestly reduce perceived muscle soreness and improve short-term range of motion, but the physiological benefits are limited; it is not essential for recovery. Efficiently, a brief 10-minute light massage yields about a 10 % reduction in soreness compared to no treatment, which may be worthwhile if you value comfort over strict efficiency.", "addressed": None},
    {"speaker": "user",  "text": "So it's not necessary?", "addressed": True},
    {"speaker": "faust", "text": "Correct. It is optional; the marginal gains do not justify the time investment for most recovery protocols.", "addressed": None},
    {"speaker": "user",  "text": "Cool.", "addressed": True},
    {"speaker": "faust", "text": "If you have another question, proceed.", "addressed": None},
    {"speaker": "user",  "text": "So who made YouTube?", "addressed": False},
    {"speaker": "user",  "text": "Who made YouTube?", "addressed": True},
    {"speaker": "faust", "text": "YouTube was founded in February 2005 by Steve Chen, Chad Hurley, and Jawed Karim.", "addressed": None},
    {"speaker": "user",  "text": "Where are they now?", "addressed": False},
    {"speaker": "user",  "text": "Where are they now?", "addressed": True},
    {"speaker": "faust", "text": "Jawed Karim has exited YouTube's day-to-day operations. As for the others, I don't know their current activities.", "addressed": None},
    {"speaker": "user",  "text": "Alright.", "addressed": False},
]


def live_before(index, lines=LIVE_22DEC, context_lines=10):
    return lines[:index][-context_lines:]

MISSED_MASSAGE = "First, how good is a massage after a workout?"
MISSED_YOUTUBE = "So who made YouTube?"


def without(transcript, *texts):
    return [e for e in transcript if e["text"] not in texts]


live = live_before(16)

VARIANTS = [
    ("clean: just the YouTube answer",          YOUTUBE),
    ("live, as it happened",                    live),
    ("live, without the missed YouTube line",   without(live, MISSED_YOUTUBE)),
    ("live, without the missed massage line",   without(live, MISSED_MASSAGE)),
    ("live, without both missed lines",         without(live, MISSED_YOUTUBE, MISSED_MASSAGE)),
]

print('Line: "Where are they now?"  (she spoke 3 seconds ago)\n')
for name, transcript in VARIANTS:
    print(f"{name:<42} {len(transcript):>2} lines  -> {addressed_confidence('Where are they now?', transcript, 3):.2f}")
