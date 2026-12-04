import os
import sys
import time

target_dir = os.path.join(os.path.dirname(__file__), "..", "src", "faust_assistant")
sys.path.append(target_dir)

from addressee import is_addressed, JUDGE_MODEL
print(f"Judge model: {JUDGE_MODEL}\n")

CHAT = [
    {"speaker": "user", "text": "Hey Faust", "addressed": True},
    {"speaker": "faust", "text": "I've been reading. What's on your mind?", "addressed": None},
]

GAMING = [
    {"speaker": "user", "text": "Okay, this level again", "addressed": False},
    {"speaker": "user", "text": "Where's the checkpoint?", "addressed": False},
]

PINEAPPLE = [
    {"speaker": "user", "text": "Faust, is pineapple on pizza good?", "addressed": True},
    {"speaker": "faust", "text": "It's tolerable at best.", "addressed": None},
]

TESTS = [
    # (text, transcript, seconds_since_reply, expected)

    # Name used to her
    ("Hey Faust, what's 12 times 4?",              [], None, True),
    ("Faust, do you ever sleep?",                  [], None, True),
    ("What do you think, Faust?",                  [], None, True),    # name at the end

    # Name used ABOUT her, not to her (your example)
    ("Hey man, I'm just talking to Faust, one sec", [], None, False),
    ("Faust is actually pretty smart",              [], None, False),
    ("I built Faust myself, she runs on my PC",     [], None, False),

    # Whisper mishearing "fast"
    ("I'm running fast today",                     [], None, False),
    ("I'm running Faust today",                    [], None, False),
    ("That went Faust",                            [], None, False),

    # Talking to yourself while gaming (your example)
    ("Ugh, this boss is so hard",                  GAMING, None, False),
    ("No no no, get out of there",                 GAMING, None, False),
    ("Where did that guy come from?",              GAMING, None, False),   # a question, but to the game
    ("Faust, any tips for this boss?",             GAMING, None, True),    # same context, but asked her

    # Follow-ups (your example)
    ("Why?",                                       PINEAPPLE, 5,   True),   # right after she spoke
    ("Why?",                                       PINEAPPLE, 600, False),  # same words, 10 minutes later
    ("Are you sure about that?",                   PINEAPPLE, 8,   True),
    ("Thanks",                                     PINEAPPLE, 4,   True),

    # Game reaction just after she spoke: recent, but not for her
    ("Oh come on, that hit me",                    GAMING + PINEAPPLE, 6, False),

    # Talking to someone else
    ("Mum, what's for dinner?",                    [], None, False),
    ("Yeah I'll be on in five minutes",            [], None, False),   # sounds like a call or chat

    # Self-talk questions
    ("Where did I put my keys?",                   [], None, False),
    ("What should I have for dinner?",             [], None, False),
    
    # Real follow-ups from the first live run
    ("I don't know, I'm bored though",    CHAT, 6, True),
    ("Well, you can ask me questions.",   CHAT, 8, True),
    ("I don't know yet.",                 CHAT, 5, True),
    ("Oh come on, that hit me",           CHAT, 6, False),   # still a game reaction
]

passed = 0

for text, transcript, seconds_since_reply, expected in TESTS:
    start = time.perf_counter()
    got = is_addressed(text, transcript, seconds_since_reply)
    elapsed = time.perf_counter() - start

    status = "PASS" if got == expected else "FAIL"
    if got == expected:
        passed += 1
    print(f"[{status}] {text!r} -> expected={expected}, got={got} ({elapsed:.2f} s)")

print(f"\nPassed {passed}/{len(TESTS)}")