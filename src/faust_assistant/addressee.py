import json
import math
import os
import re
import time
from datetime import datetime

import ollama
from llm import LOG_DIR, NUM_CTX

# --- Her name: speech-to-text often mishears "Faust" ---
SOUNDALIKES = r"(?:fast|faus|foust|fost|feast|frost|felix|felice)"
AFTER_GREETING = r"(?:fast|first|faus|foust|fost|feast|frost|felix|felice)"   # "first" only after "hey"
GREETING = r"(?:hey|hi|so|okay|ok|oh|yo|well)"

NAME_FIXES = [
    # "Hey First?"  "So fast, ..."
    (re.compile(rf"^({GREETING},?\s+){AFTER_GREETING}(?=[,?.!]|$)", re.I), r"\1Faust"),
    # "Fast, is it gonna rain?"  "Faus, what is Arknights?"
    (re.compile(rf"^{SOUNDALIKES}(?=[,?.!]|$)", re.I), "Faust"),
    # "What do you think, Felix?"
    (re.compile(rf"(,\s*){SOUNDALIKES}(?=[?.!]?$)", re.I), r"\1Faust"),
]


def fix_name(text):
    """Rewrite common mishearings of 'Faust' when they sit where you'd address her."""
    for pattern, replacement in NAME_FIXES:
        text = pattern.sub(replacement, text)
    return text


JUDGE_LOG_PATH = os.path.join(LOG_DIR, f"judge_{datetime.now():%Y-%m-%d_%H-%M-%S}.jsonl")


def log_judgement(text, transcript, seconds_since_reply, decision, source, confidence=None):
    """Save one real decision with exactly what the judge saw, so mistakes can become test cases.
    source: "judge", "orb" (clicked: skipped the judge) or "interrupted" (orb click stopped her reply)."""
    entry = {
        "time": time.time(),
        "when": f"{datetime.now():%Y-%m-%d %H:%M:%S}",
        "model": JUDGE_MODEL,
        "source": source,
        "text": text,
        "seconds_since_reply": None if seconds_since_reply is None else round(seconds_since_reply, 1),
        "decision": decision,
        "confidence": None if confidence is None else round(confidence, 3),
        "transcript": [{"speaker": e["speaker"], "text": e["text"], "addressed": e["addressed"]} for e in transcript],
    }
    with open(JUDGE_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


JUDGE_MODEL = "llama3.1:8b"

JUDGE_PROMPT = """You decide whether the user is speaking to Faust, a voice companion who is always listening.

Faust only responds when she is clearly being spoken to. She never chimes in on conversations that aren't directed at her.

The user is speaking TO Faust if:
- they address her by name, such as "Faust, what's..." or "Hey Faust"
- they ask a question or make a request that only makes sense for Faust to answer
- Faust spoke very recently, and this sounds like a follow-up to her

The user is NOT speaking to Faust if:
- they mention her but are talking about her to someone else, such as "I'm just talking to Faust"
- they are talking to someone else, on a call, or to themselves
- they are reacting to a game, video or something else
- the word "Faust" appears but makes no sense as a name there, since it may be a mishearing of "fast"

{context_heading} (oldest first):
{context}

Faust last spoke: {last_spoke}

The user just said: "{text}"

Is the user speaking to Faust? Answer only YES or NO."""

FOLLOWUP_WINDOW = 30

def format_context(transcript):
    lines = []
    for entry in transcript:
        if entry["speaker"] == "faust":
            lines.append(f"Faust: {entry['text']}")
        else:
            lines.append(f"User: {entry['text']}")
    return "\n".join(lines) if lines else "(nothing yet)"


def build_judge_prompt(text, transcript, seconds_since_reply):
    if seconds_since_reply is not None and seconds_since_reply < FOLLOWUP_WINDOW:
        last_spoke = "just now. The user is most likely still talking to her, unless they are clearly talking to someone else or reacting to something else."
        context_heading = "Recent conversation (still going)"
    else:
        last_spoke = "not recently. This cannot be a follow-up to her."
        context_heading = "Earlier conversation (this has ended; the user has not been talking to Faust since)"

    return JUDGE_PROMPT.format(
        context_heading=context_heading,
        context=format_context(transcript),
        last_spoke=last_spoke,
        text=text,
    )


def is_addressed(text, transcript, seconds_since_reply):
    """Previous judge: a plain YES/NO answer, no confidence."""
    response = ollama.chat(
        model=JUDGE_MODEL,
        messages=[{"role": "user", "content": build_judge_prompt(text, transcript, seconds_since_reply)}],
        options={"temperature": 0, "num_ctx": NUM_CTX},
        keep_alive=-1,
    )
    answer = response["message"]["content"].strip().upper()
    return answer.startswith("YES")


COMPLETE_PROMPT = """Someone is talking out loud. Here is the recent conversation:
{context}

They just said: "{text}"

Did they finish what they were saying, or did they stop mid-sentence and are clearly about to continue?
A finished thought can be very short, like "Why?", "Okay" or "Thanks", especially when it answers what was just said.
Only say UNFINISHED if the sentence is obviously cut off, like "What's the capital of" or "I was thinking maybe we could".
Ignore punctuation completely. The text comes from automatic transcription, which adds punctuation itself and is often wrong. Judge only from the words.


Answer with exactly one word: FINISHED or UNFINISHED.

Answer:"""


def is_complete(text, transcript):
    prompt = COMPLETE_PROMPT.format(context=format_context(transcript), text=text)
    response = ollama.chat(
        model=JUDGE_MODEL,
        messages=[{"role": "user", "content": prompt}],
        options={"temperature": 0, "num_ctx": NUM_CTX},
        keep_alive=-1,
    )
    answer = response["message"]["content"].strip().upper()
    return not answer.startswith("UNFINISHED")


REPLY_AT = 0.5


def _field(item, key):
    """ollama returns dicts in older versions and objects in newer ones."""
    return item.get(key) if isinstance(item, dict) else getattr(item, key, None)


def yes_probability(response):
    """How much of the model's probability went to YES rather than NO, from the logprobs of its answer."""
    for position in _field(response, "logprobs") or []:
        yes = no = 0.0
        for option in _field(position, "top_logprobs") or []:
            token = (_field(option, "token") or "").strip().upper()
            if not token:
                continue
            p = math.exp(_field(option, "logprob"))
            if "YES".startswith(token) or token.startswith("YES"):
                yes += p
            elif "NO".startswith(token) or token.startswith("NO"):
                no += p
        if yes + no > 0:
            return yes / (yes + no)
    # no usable logprobs: fall back to the plain answer
    message = _field(response, "message")
    answer = (_field(message, "content") or "").strip().upper()
    return 1.0 if answer.startswith("YES") else 0.0


def ask_judge(text, transcript, seconds_since_reply):
    """The judge's raw answer, with the probabilities of its first tokens."""
    return ollama.chat(
        model=JUDGE_MODEL,
        messages=[{"role": "user", "content": build_judge_prompt(text, transcript, seconds_since_reply)}],
        options={"temperature": 0, "num_ctx": NUM_CTX, "num_predict": 2},
        keep_alive=-1,
        logprobs=True,
        top_logprobs=10,
    )


def top_tokens(response):
    """[(token, probability), ...] at each answer position, for checking the maths by eye."""
    positions = []
    for position in _field(response, "logprobs") or []:
        options = _field(position, "top_logprobs") or []
        positions.append([(_field(o, "token"), math.exp(_field(o, "logprob"))) for o in options])
    return positions


def addressed_confidence(text, transcript, seconds_since_reply):
    """0..1: how likely the judge thinks the line was said to Faust."""
    return yes_probability(ask_judge(text, transcript, seconds_since_reply))


def judge_with_confidence(text, transcript, seconds_since_reply):
    """(decision, confidence). Decision is YES, NO or WAIT (for her, but they haven't finished)."""
    confidence = addressed_confidence(text, transcript, seconds_since_reply)
    if confidence < REPLY_AT:
        return "NO", confidence
    if not is_complete(text, transcript):
        return "WAIT", confidence
    return "YES", confidence


def judge(text, transcript, seconds_since_reply):
    return judge_with_confidence(text, transcript, seconds_since_reply)[0]


def judge_old(text, transcript, seconds_since_reply):
    """The previous judge, for comparison."""
    if not is_addressed(text, transcript, seconds_since_reply):
        return "NO"
    if not is_complete(text, transcript):
        return "WAIT"
    return "YES"
