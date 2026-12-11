import os
import sys
import time

target_dir = os.path.join(os.path.dirname(__file__), "..", "src", "faust_assistant")
sys.path.append(target_dir)

from addressee import judge, JUDGE_MODEL
print(f"Judge model: {JUDGE_MODEL}\n")

GAMING = [
    {"speaker": "user", "text": "Okay, this level again", "addressed": False},
    {"speaker": "user", "text": "Where's the checkpoint?", "addressed": False},
]

PINEAPPLE = [
    {"speaker": "user", "text": "Faust, is pineapple on pizza good?", "addressed": True},
    {"speaker": "faust", "text": "It's tolerable at best.", "addressed": None},
]

CHAT = [
    {"speaker": "user", "text": "Hey Faust", "addressed": True},
    {"speaker": "faust", "text": "I've been reading. What's on your mind?", "addressed": None},
]


THERMO = [
    {"speaker": "user", "text": "What is thermodynamics?", "addressed": False},
    {"speaker": "user", "text": "Faust", "addressed": True},
    {"speaker": "faust", "text": "Thermodynamics. A set of principles describing the relationships between heat, work, and energy.", "addressed": None},
    {"speaker": "user", "text": "All right", "addressed": False},
]

TESTS = [
    # (text, transcript, seconds_since_reply, expected)

    # Name used to her
    ("Hey Faust, what's 12 times 4?",               [], None, "YES"),
    ("Faust, do you ever sleep?",                   [], None, "YES"),
    ("What do you think, Faust?",                   [], None, "YES"),    # name at the end

    # Name used ABOUT her, not to her
    ("Hey man, I'm just talking to Faust, one sec", [], None, "NO"),
    ("Faust is actually pretty smart",              [], None, "NO"),
    ("I built Faust myself, she runs on my PC",     [], None, "NO"),

    # Whisper mishearing "fast"
    ("I'm running fast today",                      [], None, "NO"),
    ("I'm running Faust today",                     [], None, "NO"),
    ("That went Faust",                             [], None, "NO"),

    # Talking to yourself while gaming
    ("Ugh, this boss is so hard",                   GAMING, None, "NO"),
    ("No no no, get out of there",                  GAMING, None, "NO"),
    ("Where did that guy come from?",               GAMING, None, "NO"),   # a question, but to the game
    ("Faust, any tips for this boss?",              GAMING, None, "YES"),  # same context, but asked her

    # Follow-ups
    ("Why?",                                        PINEAPPLE, 5,   "YES"),  # right after she spoke
    ("Why?",                                        PINEAPPLE, 600, "NO"),   # same words, 10 minutes later
    ("Are you sure about that?",                    PINEAPPLE, 8,   "YES"),
    ("Thanks",                                      PINEAPPLE, 4,   "YES"),

    # Game reaction just after she spoke: recent, but not for her
    ("Oh come on, that hit me",                     GAMING + PINEAPPLE, 6, "NO"),

    # Talking to someone else
    ("Mum, what's for dinner?",                     [], None, "NO"),
    ("Yeah I'll be on in five minutes",             [], None, "NO"),   # sounds like a call or chat

    # Self-talk questions
    ("Where did I put my keys?",                    [], None, "NO"),
    ("What should I have for dinner?",              [], None, "NO"),

    # Real follow-ups from the first live run
    ("I don't know, I'm bored though",              CHAT, 6, "YES"),
    ("Well, you can ask me questions.",             CHAT, 8, "YES"),
    ("I don't know yet.",                           CHAT, 5, "YES"),
    ("Oh come on, that hit me",                     CHAT, 6, "NO"), 

    # Unfinished sentences
    ("Okay, guess we need to tweak a little bit of", CHAT, 5, "NO"),
    ("Faust, what's the capital of",                [], None, "WAIT"),
    ("Faust, what's the capital of Japan?",         [], None, "YES"),
    ("I was thinking maybe we could",               CHAT, 5, "WAIT"),
    ("Faust, what is the capital of?",             [], None, "WAIT"), 
    
     # Name in different positions, and names of other people
    ("So Faust, what do you reckon?",               [], None, "YES"),
    ("Thanks, Faust",                               PINEAPPLE, 600, "YES"),  # long gap, but uses her name
    ("Faust, why?",                                 PINEAPPLE, 600, "YES"),  # same "why", long gap, but named
    ("Should I ask Faust about this?",              [], None, "NO"),         # about her, to someone else
    ("Hey Sam, can you pass the remote?",           [], None, "NO"),         # someone else's name

    # Talking to someone else right after she spoke
    ("Sam, did you hear that?",                     PINEAPPLE, 5, "NO"),

    # Calls, reading aloud, thinking aloud
    ("Yeah no worries, see you tomorrow",           [], None, "NO"),
    ("And the river flows gently into the sea",     [], None, "NO"),         # reading aloud
    ("Hmm, what was that word again?",              [], None, "NO"),

    # More "fast" mishearings
    ("Fast forward to the end",                     [], None, "NO"),
    ("Faust forward to the end",                    [], None, "NO"),

    # Follow-ups that are statements or disagreement
    ("That's interesting",                          PINEAPPLE, 6, "YES"),
    ("No, I think you're wrong",                    PINEAPPLE, 5, "YES"),
    ("Can you elaborate?",                          THERMO, 8, "YES"),   # exact live context where it got WAIT

    # More unfinished sentences
    ("Faust, can you remind me to",                 [], None, "WAIT"),
    ("Faust, can you remind me to call mum",        [], None, "YES"),
    ("So then I told him that",                     [], None, "NO"),         # unfinished, but not for her: no wait
    ("I was thinking we could",                     PINEAPPLE, 600, "NO"),   # unfinished, long gap, no name
]


# --- Summary: what kind of mistakes? ---
CATEGORY = {
    ("NO", "YES"):    "false alarm",
    ("NO", "WAIT"):   "false alarm",   # the timeout makes her reply anyway
    ("YES", "NO"):    "miss",
    ("WAIT", "NO"):   "miss",
    ("WAIT", "YES"):  "cut-off",
    ("YES", "WAIT"):  "slow",
}

results = []   # (expected, got, elapsed)

for text, transcript, seconds_since_reply, expected in TESTS:
    start = time.perf_counter()
    got = judge(text, transcript, seconds_since_reply)
    elapsed = time.perf_counter() - start
    results.append((expected, got, elapsed))

    status = "PASS" if got == expected else "FAIL"
    print(f"[{status}] {text!r} -> expected={expected}, got={got} ({elapsed:.2f} s)")
    
passed = sum(1 for e, g, _ in results if e == g)
print(f"\nPassed {passed}/{len(results)}")

counts = {"false alarm": 0, "miss": 0, "cut-off": 0, "slow": 0}
for expected, got, _ in results:
    if expected != got:
        counts[CATEGORY[(expected, got)]] += 1

print("\nMistakes by type (worst first):")
for name in ["false alarm", "cut-off", "miss", "slow"]:
    print(f"  {name:12} {counts[name]}")

times = [t for _, _, t in results[1:]]   # skip the first call (may include model loading)
print(f"\nSpeed: average {sum(times) / len(times):.2f} s, slowest {max(times):.2f} s")