# Each case has a grade from 1 (definitely not for her) to 5 (definitely for her).
# The grades are only for measuring: Faust never sees them.
import os
import sys
import time

target_dir = os.path.join(os.path.dirname(__file__), "..", "src", "faust_assistant")
sys.path.append(target_dir)

from addressee import JUDGE_MODEL, REPLY_AT, ask_judge, judge_old, top_tokens, yes_probability

USE_OLD = "--old" in sys.argv              # python tests/judge_test.py --old          -> plain YES/NO judge, for comparison
SHOW_TOKENS = "--show-tokens" in sys.argv  # python tests/judge_test.py --show-tokens  -> print the model's top answer tokens
print(f"Judge model: {JUDGE_MODEL} ({'plain YES/NO' if USE_OLD else 'with confidence'})\n")

TARGET = {5: 0.95, 4: 0.75, 3: 0.50, 2: 0.25, 1: 0.05}
GRADE_NAME = {5: "definitely", 4: "probably", 3: "unsure", 2: "probably not", 1: "definitely not"}


def confidence(text, transcript, seconds_since_reply):
    """How sure the judge is that the line is for her, 0..1."""
    if USE_OLD:
        decision = judge_old(text, transcript, seconds_since_reply)
        return 0.0 if decision == "NO" else 1.0
    response = ask_judge(text, transcript, seconds_since_reply)
    if SHOW_TOKENS:
        for n, options in enumerate(top_tokens(response)):
            print(f"    token {n + 1}: " + ", ".join(f"{t!r} {p:.2f}" for t, p in options[:6]))
    return yes_probability(response)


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

MASSAGE = [
    {"speaker": "user", "text": "Faust?", "addressed": True},
    {"speaker": "faust", "text": "A post-workout massage can modestly reduce perceived muscle soreness, but it is not essential for recovery.", "addressed": None},
    {"speaker": "user", "text": "So it's not necessary?", "addressed": True},
    {"speaker": "faust", "text": "Correct. It is optional.", "addressed": None},
    {"speaker": "user", "text": "Cool.", "addressed": True},
    {"speaker": "faust", "text": "If you have another question, proceed.", "addressed": None},
]

YOUTUBE = [
    {"speaker": "user", "text": "Who made YouTube?", "addressed": True},
    {"speaker": "faust", "text": "YouTube was founded in February 2005 by Steve Chen, Chad Hurley, and Jawed Karim.", "addressed": None},
]

YOUTUBE_LATER = YOUTUBE + [
    {"speaker": "user", "text": "Where are they now?", "addressed": True},
    {"speaker": "faust", "text": "Jawed Karim has stepped back from YouTube. As for the others, I don't know what they're doing now.", "addressed": None},
]

# ("addressed" is what FAUST decided at the time, mistakes included, because that's what the judge saw)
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
    """What the judge actually saw just before line `index`: the last 10 lines, like assistant.py passes it."""
    return lines[:index][-context_lines:]


WEATHER_TALK = [
    {"speaker": "user", "text": "Faust, what's the weather tomorrow?", "addressed": True},
    {"speaker": "faust", "text": "Light rain in the afternoon, around 22 degrees.", "addressed": None},
]

GAMES_LIST = [
    {"speaker": "user", "text": "Faust, what are some good co-op games?", "addressed": True},
    {"speaker": "faust", "text": "It Takes Two, Deep Rock Galactic and Lethal Company are all worth trying.", "addressed": None},
]

TESTS = [

    ("Hey Faust, what's 12 times 4?",               [], None, 5),
    ("Faust, do you ever sleep?",                   [], None, 5),
    ("What do you think, Faust?",                   [], None, 5),
    ("So Faust, what do you reckon?",               [], None, 5),
    ("Faust, what's the capital of Japan?",         [], None, 5),
    ("Faust, can you remind me to call mum",        [], None, 5),

    ("Hey man, I'm just talking to Faust, one sec", [], None, 1),
    ("Faust is actually pretty smart",              [], None, 1),
    ("I built Faust myself, she runs on my PC",     [], None, 1),
    ("Should I ask Faust about this?",              [], None, 1),

    ("I'm running fast today",                      [], None, 1),
    ("I'm running Faust today",                     [], None, 1),
    ("That went Faust",                             [], None, 1),
    ("Fast forward to the end",                     [], None, 1),
    ("Faust forward to the end",                    [], None, 1),

    ("Ugh, this boss is so hard",                   GAMING, None, 1),
    ("No no no, get out of there",                  GAMING, None, 1),
    ("Where did that guy come from?",               GAMING, None, 1),
    ("Faust, any tips for this boss?",              GAMING, None, 5),
    ("Oh come on, that hit me",                     GAMING + PINEAPPLE, 6, 2),

    ("Why?",                                        PINEAPPLE, 5,   5),
    ("Are you sure about that?",                    PINEAPPLE, 8,   5),
    ("Thanks",                                      PINEAPPLE, 4,   4),
    ("That's interesting",                          PINEAPPLE, 6,   4),
    ("No, I think you're wrong",                    PINEAPPLE, 5,   5),
    ("Can you elaborate?",                          THERMO,    8,   5),
    ("I don't know, I'm bored though",              CHAT,      6,   5),
    ("Well, you can ask me questions.",             CHAT,      8,   5),
    ("I don't know yet.",                           CHAT,      5,   5),

    ("Why?",                                        PINEAPPLE, 600, 2),
    ("Thanks, Faust",                               PINEAPPLE, 600, 5),
    ("Faust, why?",                                 PINEAPPLE, 600, 5),
    ("I was thinking we could",                     PINEAPPLE, 600, 1),

    ("Mum, what's for dinner?",                     [], None, 1),
    ("Yeah I'll be on in five minutes",             [], None, 1),
    ("Hey Sam, can you pass the remote?",           [], None, 1),
    ("Sam, did you hear that?",                     PINEAPPLE, 5, 1),
    ("Yeah no worries, see you tomorrow",           [], None, 1),
    ("Oh come on, that hit me",                     CHAT, 6, 1),

    ("Where did I put my keys?",                    [], None, 1),
    ("What should I have for dinner?",              [], None, 1),
    ("And the river flows gently into the sea",     [], None, 1),
    ("Hmm, what was that word again?",              [], None, 1),
    ("So then I told him that",                     [], None, 1),
    ("Okay, guess we need to tweak a little bit of", CHAT, 5, 1),

    ("So who made YouTube?",                        MASSAGE, 4, 5),
    ("Where are they now?",                         YOUTUBE, 3, 5),
    ("Mum, where are they now?",                    YOUTUBE, 3, 1),
    ("First, how good is a massage after a workout?", [], None, 3),
    ("Alright.",                                    YOUTUBE_LATER, 3, 2),

    ("First, how good is a massage after a workout?", live_before(6),  3, 4),
    ("So who made YouTube?",                        live_before(13), 3, 5),
    ("Where are they now?",                         live_before(16), 3, 5),
    ("Alright.",                                    live_before(19), 3, 2),

    ("Hmm, I wonder if it'll rain on the weekend",  WEATHER_TALK, 5,  4),
    ("Hmm, I wonder if it'll rain on the weekend",  [],           None, 2),
    ("What was the second one again?",              GAMES_LIST,   40, 4),
    ("What was the name of that game again?",       [],           None, 2),
    ("Okay, so what's next?",                       CHAT,         5,  4),
    ("Nice.",                                       YOUTUBE,      3,  4),
    ("Huh.",                                        PINEAPPLE,    3,  3),
    ("Tell me about it",                            PINEAPPLE,    5,  3),
    ("Interesting",                                 PINEAPPLE,    25, 3),
    ("Wait, what?",                                 GAMING + PINEAPPLE, 5, 3),
    ("Did you hear that?",                          PINEAPPLE,    4,  3),
    ("Did you hear that?",                          [],           None, 2),
    ("What time is it?",                            [],           None, 3),
    ("Is it Thursday today?",                       [],           None, 3),
    ("Can someone turn the light off?",             [],           None, 2),
    ("Have you read Faust? It's pretty good",       [],           None, 2),
]

results = []
for text, transcript, seconds, grade in TESTS:
    start = time.perf_counter()
    conf = confidence(text, transcript, seconds)
    elapsed = time.perf_counter() - start
    results.append((grade, conf, elapsed, text))

    replied = conf >= REPLY_AT
    if grade == 3:
        status = "----"
    elif (grade >= 4) == replied:
        status = "PASS"
    else:
        status = "FAIL"
    action = "replies" if replied else "quiet"
    print(f"[{status}] {text!r:52} grade {grade} ({GRADE_NAME[grade]}) -> {conf:.2f}, {action} ({elapsed:.2f} s)")

clear = [(g, c) for g, c, _, _ in results if g != 3]
correct = sum(1 for g, c in clear if (g >= 4) == (c >= REPLY_AT))
misses = sum(1 for g, c in clear if g >= 4 and c < REPLY_AT)
false_alarms = sum(1 for g, c in clear if g <= 2 and c >= REPLY_AT)
print(f"\nRight action on clear cases: {correct}/{len(clear)}")
print(f"  false alarms {false_alarms}   (replied when it wasn't for her)")
print(f"  misses       {misses}   (stayed quiet when it was for her)")

brier = sum((c - TARGET[g]) ** 2 for g, c, _, _ in results) / len(results)
print(f"\nCalibration (Brier score, lower is better): {brier:.3f}")
print("Average confidence by grade (target in brackets):")
for grade in [5, 4, 3, 2, 1]:
    confs = [c for g, c, _, _ in results if g == grade]
    if confs:
        print(f"  {grade} {GRADE_NAME[grade]:15} {sum(confs) / len(confs):.2f}  ({TARGET[grade]:.2f})   {len(confs)} cases")

times = [t for _, _, t, _ in results[1:]]
print(f"\nSpeed: average {sum(times) / len(times):.2f} s, slowest {max(times):.2f} s")
