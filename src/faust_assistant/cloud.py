# src/faust_assistant/cloud.py
# Everything that talks to Groq: Faust's replies, with web_search tool calling.
import json
import os
import time
from datetime import datetime

from groq import Groq

from llm import SYSTEM_PROMPT, KNOWLEDGE_NOTE, PERSONA_TEMPERATURE, split_sentence, clock_note
from lookup import LOCATION, search
from config import load_settings

client = None


def set_api_key(key):
    """Swap the Groq key while FAUST runs. A blank key means local-only: the fallback takes over."""
    global client
    client = Groq(api_key=key, timeout=5, max_retries=0) if key else None   # fail fast so the local fallback takes over


set_api_key(load_settings()["GROQ_API_KEY"])

CLOUD_MODEL = "openai/gpt-oss-120b"

# The tool as the model sees it: a name, what it's for, and its one argument.
SEARCH_TOOL = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": (
            "Search the web for information Faust could not know without looking it up: "
            "things that change over time, recent events, or niche and recent named things. "
            "Only use it when the answer depends on that information."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "A short search query of 3 to 8 words. Add the user's location only "
                        "when the question is about something local."
                    ),
                },
            },
            "required": ["query"],
        },
    },
}

TOOL_NOTE = """{clock} The user lives in {location}.
Faust can use the web_search tool when a good answer needs current or specialised information she couldn't otherwise know. For anything else, she simply replies."""


def check_client():
    if client is None:
        raise RuntimeError("GROQ_API_KEY is missing from .env")


def build_messages(history, knowledge=None):
    """Persona + tool note first, then the conversation. Knowledge goes just before the latest line."""
    system = SYSTEM_PROMPT + "\n\n" + TOOL_NOTE.format(
        clock=clock_note(), location=LOCATION)
    messages = [{"role": "system", "content": system}] + history
    if knowledge:
        note = {"role": "system", "content": KNOWLEDGE_NOTE.format(knowledge=knowledge)}
        messages = messages[:-1] + [note] + messages[-1:]
    return messages


def stream_groq(messages, use_tool):
    """Yields ("sentence", text) as sentences complete, or a single ("tool", query)."""
    check_client()
    kwargs = {"tools": [SEARCH_TOOL], "tool_choice": "auto"} if use_tool else {}
    stream = client.chat.completions.create(
        model=CLOUD_MODEL, messages=messages, stream=True,
        temperature=PERSONA_TEMPERATURE, reasoning_effort="low", **kwargs)

    buffer, args, called = "", "", False
    for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta
        if delta.tool_calls:                      # the model chose to search
            called = True
            args += delta.tool_calls[0].function.arguments or ""
            continue
        if delta.content:
            buffer += delta.content
            while True:                           # a chunk might finish more than one sentence
                sentence, buffer = split_sentence(buffer)
                if sentence is None:
                    break
                if sentence:
                    yield "sentence", sentence

    if called:
        yield "tool", json.loads(args or "{}").get("query")
    elif buffer.strip():
        yield "sentence", buffer.strip()


def stream_reply(history, text):
    """Faust's reply, one sentence at a time. Searches first if Groq asks to."""
    history.append({"role": "user", "content": text})
    sentences, query = [], None

    for kind, value in stream_groq(build_messages(history), use_tool=True):
        if kind == "tool":
            query = value
            break
        sentences.append(value)
        yield value

    if query:                                    # second call, with the search results
        t = time.perf_counter()
        knowledge = search(query)
        print(f"  [lookup: {query} ({time.perf_counter() - t:.2f} s)]")
        for _, sentence in stream_groq(build_messages(history, knowledge), use_tool=False):
            sentences.append(sentence)
            yield sentence

    history.append({"role": "assistant", "content": " ".join(sentences)})


def to_history(transcript):
    """Test transcripts use speaker/text; the persona call uses role/content."""
    return [{"role": "user" if line["speaker"] == "user" else "assistant",
             "content": line["text"]} for line in transcript]


def route(text, transcript):
    """Same decision as stream_reply, for lookup_test.py: a query or None."""
    check_client()
    history = to_history(transcript) + [{"role": "user", "content": text}]
    response = client.chat.completions.create(
        model=CLOUD_MODEL, messages=build_messages(history),
        tools=[SEARCH_TOOL], tool_choice="auto",
        temperature=0, reasoning_effort="low")
    message = response.choices[0].message
    if not message.tool_calls:
        return None
    return json.loads(message.tool_calls[0].function.arguments).get("query") or None
