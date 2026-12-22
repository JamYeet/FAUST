# src/faust_assistant/lookup.py
import os
from datetime import datetime

import ollama
from tavily import TavilyClient

import time

from llm import MODEL, NUM_CTX
from addressee import format_context
from config import load_settings

client = None


def set_api_key(key):
    """Swap the Tavily key while FAUST runs. A blank key means no web search."""
    global client
    client = TavilyClient(api_key=key) if key else None


set_api_key(load_settings()["TAVILY_API_KEY"])

LOCATION = "Sydney, Australia"
MAX_RESULTS = 3          # how many search results to keep
MAX_CHARS = 500          # trim each result so it fits in her context
SEARCH_TIMEOUT = 5       # seconds; if the Gesellschaft is slow, answer without it

ROUTER_PROMPT = """You decide whether answering the user needs a quick lookup of current or specialised information, and if so, you write the search query.

Today is {today}. The user lives in {location}.

A lookup IS needed for:
- anything that changes over time: weather and forecasts, news, recent events, sports results, prices, exchange rates, release dates, opening hours, who currently holds a role
- specific named things that are niche or recent, which a well-read person might not know: a particular game, app, product, person, show or company, especially anything from the last few years
- updates or details about those things, such as a game's latest patch or a product's specs
- a follow-up that asks something new about a topic you just looked up, such as "What about Thursday?" after a weather question

A lookup is NOT needed for:
- general knowledge that doesn't change: definitions, science, maths, history, geography, how things work
- opinions, preferences, feelings, jokes, games or hypotheticals
- greetings, thanks, small talk and short reactions like "okay" or "nice"
- reactions, acknowledgements or corrections, even right after a lookup, such as "okay", "good", "that's wrong" or "didn't you?"
- questions about Faust herself or about this conversation
- advice, ideas or anything creative
- the current time or date
- anything too vague to search for

If a lookup is needed, write a short search query of 3 to 8 words:
- leave out filler like "Faust", "hey", "can you tell me" and "what about"
- use the conversation to fill in what a follow-up refers to
- for weather, local events, local news or opening hours, add {location} unless another place is named. Never add a location or a year to games, products, companies, people or general topics
- when timing matters, use real dates based on today, not words like "tomorrow"

Recent conversation (oldest first):
{context}

The user just said: "{text}"

Answer with exactly one line: either NONE, or the search query and nothing else.

Answer:"""


def route(text, transcript):
    prompt = ROUTER_PROMPT.format(
        today=f"{datetime.now():%A %d %B %Y}",   # e.g. "Tuesday 15 December 2026"
        location=LOCATION,
        context=format_context(transcript),
        text=text,
    )
    response = ollama.chat(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        options={"temperature": 0, "num_ctx": NUM_CTX},
        keep_alive=-1,
    )
    answer = response["message"]["content"].strip().strip('"').splitlines()[0]
    if not answer or answer.upper().startswith("NONE"):
        return None
    return answer


def search(query):
    if client is None:
        return None
    try:
        results = client.search(query, max_results=MAX_RESULTS, timeout=SEARCH_TIMEOUT)
    except Exception as e:
        print(f"  [lookup failed: {e}]")
        return None

    pieces = []
    for r in results.get("results", []):
        pieces.append(f"- {r['title']}: {r['content'][:MAX_CHARS]}")
    return "\n".join(pieces) if pieces else None


def lookup(text, transcript):
    query = route(text, transcript)
    if query is None:
        return None
    t = time.perf_counter()
    knowledge = search(query)
    print(f"  [lookup: {query} ({time.perf_counter() - t:.2f} s)]")
    return knowledge