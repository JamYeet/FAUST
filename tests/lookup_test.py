# tests/lookup_test.py
import os
import sys
import time

target_dir = os.path.join(os.path.dirname(__file__), "..", "src", "faust_assistant")
sys.path.append(target_dir)

from lookup import route
from cloud import route, CLOUD_MODEL
print(f"Router model: {CLOUD_MODEL}\n")




WEATHER = [
    {"speaker": "user", "text": "Faust, what's the weather tomorrow?", "addressed": True},
    {"speaker": "faust", "text": "Sunny, around 28 degrees.", "addressed": None},
]

GAME = [
    {"speaker": "user", "text": "Faust, did we win the game?", "addressed": True},
    {"speaker": "faust", "text": "You did, three to one.", "addressed": None},
]

CHAT = [
    {"speaker": "user", "text": "Hey Faust", "addressed": True},
    {"speaker": "faust", "text": "I've been reading. What's on your mind?", "addressed": None},
]

JOKE = [
    {"speaker": "user", "text": "Faust, tell me a joke", "addressed": True},
    {"speaker": "faust", "text": "I told a joke about time travel once. You didn't like it.", "addressed": None},
]

OPINION = [
    {"speaker": "user", "text": "Faust, is pineapple on pizza good?", "addressed": True},
    {"speaker": "faust", "text": "It's tolerable at best.", "addressed": None},
]

FACT = [
    {"speaker": "user", "text": "Faust, what's thermodynamics?", "addressed": True},
    {"speaker": "faust", "text": "The study of heat, work and energy.", "addressed": None},
]

LIMBUS = [
    {"speaker": "user", "text": "Faust, when's the next Limbus Company update?", "addressed": True},
    {"speaker": "faust", "text": "The next one is due on Thursday.", "addressed": None},
]

TESTS = [
    # (text, transcript, should_search)

    # Changes over time
    ("What's the weather like tomorrow?",          [], True),
    ("Is Bunnings open on Sunday?",                [], True),
    ("Who won the cricket last night?",            [], True),
    ("What's happening in the news today?",        [], True),

    # Niche or recent named things
    ("When's the next Limbus Company update?",     [], True),

    # Follow-ups that ask something new
    ("What about the weekend?",                    WEATHER, True),
    ("No, I meant in Melbourne",                   WEATHER, True),   # correction that changes the question

    # Requests for her, not for the internet
    ("Give me a topic",                            CHAT, False),     # live false lookup
    ("Tell me a joke",                             [], False),

    # Greetings, small talk, reactions
    ("Hey Faust",                                  [], False),
    ("How are you?",                               CHAT, False),
    ("Nice!",                                      GAME, False),
    ("Okay, thanks",                               WEATHER, False),  # reaction right after a lookup

    # General knowledge that doesn't change
    ("What's the capital of Japan?",               [], False),
    ("How do I boil an egg?",                      [], False),

    # Reactions after different contexts (not weather)
    ("Haha, good one",                             JOKE, False),
    ("That's terrible",                            JOKE, False),
    ("Fair enough",                                OPINION, False),
    ("No way, you're wrong",                       OPINION, False),   # disagreement, not a question
    ("Oh, cool",                                   FACT, False),
    ("Makes sense",                                FACT, False),
    ("Nice, can't wait",                           LIMBUS, False),    # reaction right after a lookup

    # Follow-ups that need her, not the internet
    ("Why do you think that?",                     OPINION, False),
    ("Can you explain it more simply?",            FACT, False),
    ("Give me another one",                        JOKE, False),

    # Vague or conversational, nothing to search
    ("I'm bored",                                  CHAT, False),
    ("What should we talk about?",                 CHAT, False),
    ("What were we just talking about?",           FACT, False),      # about this conversation

    # Tricky should-search
    ("How much is a PS5 right now?",               [], True),          # price changes
    ("Who's the Prime Minister of Australia?",     [], True),          # who currently holds a role
    ("What's the Aussie dollar worth in US dollars?", [], True),       # exchange rate
    ("Is Elden Ring Nightreign any good?",         [], True),          # recent named game
    ("What's in the patch notes?",                 LIMBUS, True),      # follow-up asking something new
    ("Is it going to rain this arvo?",             [], True),          # weather in slang
    ("When does the next Spider-Man movie come out?", [], True),       # release date
]

results = []   # (should_search, query, elapsed)

for text, transcript, should_search in TESTS:
    start = time.perf_counter()
    while True:
        try:
            query = route(text, transcript)
            break
        except Exception as e:
            if "rate_limit" not in str(e):
                raise
            response = getattr(e, "response", None)   # Groq says how long to wait
            wait = float(response.headers.get("retry-after", 5)) + 0.5 if response is not None else 5
            print(f"  (rate limited, waiting {wait:.1f} s)")
            time.sleep(wait)
    elapsed = time.perf_counter() - start
    results.append((should_search, query, elapsed))

    searched = query is not None
    status = "PASS" if searched == should_search else "FAIL"
    print(f"[{status}] {text!r} -> {query or 'NONE'} ({elapsed:.2f} s)")

passed = sum(1 for s, q, _ in results if (q is not None) == s)
print(f"\nPassed {passed}/{len(results)}")

missed = sum(1 for s, q, _ in results if s and q is None)
false_lookups = sum(1 for s, q, _ in results if not s and q is not None)
print("\nMistakes by type:")
print(f"  false lookup {false_lookups}")   # slow and off-topic replies
print(f"  missed       {missed}")          # she guesses instead of knowing

times = [t for _, _, t in results[1:]]   # skip the first call (may include model loading)
print(f"\nSpeed: average {sum(times) / len(times):.2f} s, slowest {max(times):.2f} s")