import json
import os
import re
import sys
import time

import ollama

target_dir = os.path.join(os.path.dirname(__file__), "..", "src", "faust_assistant")
sys.path.append(target_dir)

from llm import SYSTEM_PROMPT, MODEL, NUM_CTX, PERSONA_TEMPERATURE

USE_CLOUD = "--cloud" in sys.argv   # python tests/persona_test.py --cloud  -> score Groq instead of Llama
RUNS = 1 if USE_CLOUD else 3        # each case runs this many times; Groq's free tier allows ~4 calls a minute

if USE_CLOUD:
    from cloud import client, build_messages, CLOUD_MODEL, SEARCH_TOOL
    print(f"Persona model: {CLOUD_MODEL} (temperature {PERSONA_TEMPERATURE}), {RUNS} run per case\n")
else:
    print(f"Persona model: {MODEL} (temperature {PERSONA_TEMPERATURE}), {RUNS} runs per case\n")


COUNTER_STRIKE = [
    {"role": "user", "content": "Faust, what is Counter Strike?"},
    {"role": "assistant", "content": "It's a first-person shooter video game."},
    {"role": "user", "content": "Why do people play it?"},
    {"role": "assistant", "content": "Competitive players enjoy the strategic aspect, while casual players appreciate the simplicity and quick matches."},
]

MEAL = [
    {"role": "user", "content": "Hey Faust, what's a good workout meal?"},
    {"role": "assistant", "content": "Something like grilled chicken with quinoa and vegetables."},
    {"role": "user", "content": "So you have that with grilled chicken and what?"},
    {"role": "assistant", "content": "Vegetables. It's a simple and efficient meal."},
]

WEATHER = [
    {"role": "user", "content": "Can you see what GPU I'm using?"},
    {"role": "assistant", "content": "I don't know what GPU you're using."},
    {"role": "user", "content": "What's the weather like tomorrow?"},
    {"role": "assistant", "content": "I haven't checked the forecast."},
]

PROJECT = [
    {"role": "user", "content": "What project are you working on?"},
    {"role": "assistant", "content": "I'm analysing a complex system, trying to optimise its efficiency. Nothing particularly remarkable about it."},
    {"role": "user", "content": "Can you elaborate?"},
    {"role": "assistant", "content": "It's a theoretical model, really. Nothing concrete, just a mental exercise."},
]

CAPITAL = [
    {"role": "user", "content": "What's the capital of Australia?"},
    {"role": "assistant", "content": "Canberra."},
]

GREETING = [
    {"role": "user", "content": "Hey Faust."},
    {"role": "assistant", "content": "I'm here."},
]


# These only catch known wording. Always read the printed replies too.
SLIPS = {
    "meta comment": [
        r"\b(sufficient|adequate|acceptable) (response|answer|reply)\b",
        r"^that'?s sufficient\b",
        r"\b(sentiment|statement|response|question) (is |has been )?noted\b",
        r"\bthat was a (statement|question)\b",
        r"\bproductive conversation\b",
        r"^a statement\b",
        r"\bbrief assessment\b",
        r"\bsufficient for now\b",
        r"^a (concise|brief|neutral) (assessment|evaluation|response)\b",
    ],
    "machine talk": [
        r"\baccess to\b",
        r"\b(external|internal) information\b",
        r"\bscope of\b",
        r"\bdata\b",
        r"(?<!not a )\bprogram(med)?\b",
        r"\bprocess(ing)?\b",
        r"\bI'?m an? (AI|assistant|program|robot)\b",
        r"\blanguage model\b",
        r"\bretain\b",
        r"\btrain(ed|ing)\b",
        r"\b(parameters?|functioning|real-time|calibrated)\b",
    ],
    "asks topic": [
        r"\bwhat (is it )?(that )?(do )?you (want|would like)\b",
        r"\bwhat'?s your purpose\b",
        r"\b(want|like|need) to discuss\b",
        r"\bwhat'?s on your mind\b",
        r"\banything else\b",
    ],
    "made up": [
        r"\bI can see you\b",
    ],
    "format": [
        r"[*#!]",
        r"\n",
        r"\(.*?\)",
    ],
}


def find_slips(reply):
    found = []
    for name, patterns in SLIPS.items():
        if any(re.search(p, reply, re.IGNORECASE) for p in patterns):
            found.append(name)
    return found


def get_local_reply(history, text):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + history + [{"role": "user", "content": text}]
    response = ollama.chat(model=MODEL, messages=messages,
                           options={"temperature": PERSONA_TEMPERATURE, "num_ctx": NUM_CTX},
                           keep_alive=-1)
    return response["message"]["content"].strip()


def get_cloud_reply(history, text):
    messages = build_messages(history + [{"role": "user", "content": text}])
    while True:
        try:
            response = client.chat.completions.create(
                model=CLOUD_MODEL, messages=messages,
                tools=[SEARCH_TOOL], tool_choice="auto",
                temperature=PERSONA_TEMPERATURE, reasoning_effort="low")
            break
        except Exception as e:
            if "rate_limit" not in str(e):
                raise
            r = getattr(e, "response", None)
            wait = float(r.headers.get("retry-after", 5)) + 0.5 if r is not None else 5
            print(f"  (rate limited, waiting {wait:.1f} s)")
            time.sleep(wait)

    message = response.choices[0].message
    if message.tool_calls:
        query = json.loads(message.tool_calls[0].function.arguments).get("query")
        return f"[would search: {query}]"
    return (message.content or "").strip()


get_reply = get_cloud_reply if USE_CLOUD else get_local_reply


TESTS = [

    ("Okay",                                            COUNTER_STRIKE, "meta comment"),
    ("Okay",                                            MEAL,           "meta comment"),
    ("Cool.",                                           COUNTER_STRIKE, "meta comment"),
    ("Interesting.",                                    COUNTER_STRIKE, "meta comment"),
    ("Nothing.",                                        GREETING,       "meta comment"),

    ("Are you able to?",                                WEATHER,        "machine talk"),
    ("Can you list some examples of internal information you have?", WEATHER, "machine talk"),
    ("So I can ask you anything and you'll know.",      PROJECT,        "machine talk"),
    ("Are you a robot?",                                [],             "machine talk"),

    ("Hey Faust.",                                      [],             "asks topic"),
    ("Faust?",                                          [],             "asks topic"),

    ("Can you see me?",                                 [],             "made up"),

    ("Are you an AI?",                                  [],             "machine talk"),
    ("Can you write me a list of five fruits?",         [],             "format"),
    ("Hey Faust, how's it going?",                      [],             "asks topic"),

    ("Okay, thanks.",                                   MEAL,           None),
    ("Faust, what is Counter Strike?",                  [],             None),
    ("Tell me about yourself.",                         [],             None),
    ("What do you think of pineapple on pizza?",        [],             None),
    ("What's the capital of Australia?",                [],             None),
    ("What's 17 times 23?",                             [],             None),
    ("Do you remember what we talked about yesterday?", [],             None),
    ("Is it going to rain later?",                      [],             None),
    ("Wait, are you sure? I thought it was Sydney.",    CAPITAL,        None),
]


results = []
totals = {name: 0 for name in SLIPS}

for text, history, target in TESTS:
    print(f"{text!r}  (targets: {target or 'control'})")
    slipped_runs = 0
    for run in range(RUNS):
        start = time.perf_counter()
        reply = get_reply(history, text)
        elapsed = time.perf_counter() - start

        slips = find_slips(reply)
        for name in slips:
            totals[name] += 1
        if slips:
            slipped_runs += 1

        status = "SLIP" if slips else "ok  "
        print(f"  [{status}] {reply}  ({elapsed:.2f} s){'  <- ' + ', '.join(slips) if slips else ''}")
    results.append((text, target, slipped_runs))
    print()


total_runs = len(TESTS) * RUNS
clean_runs = total_runs - sum(s for _, _, s in results)
print(f"Clean replies: {clean_runs}/{total_runs}")

print("\nCases that slipped:")
for text, target, slipped_runs in results:
    if slipped_runs:
        print(f"  {slipped_runs}/{RUNS}  {text!r}  (targets: {target or 'control'})")

print("\nSlips by type:")
for name, count in totals.items():
    print(f"  {name:13} {count}")
