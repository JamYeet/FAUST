# src/faust_assistant/cloud.py
# Everything that talks to Groq. Step 1: decide whether to search, using tool calling.
import json
import os
from datetime import datetime

from dotenv import load_dotenv
from groq import Groq

from addressee import format_context
from lookup import LOCATION

load_dotenv()                                   # reads GROQ_API_KEY from .env
API_KEY = os.getenv("GROQ_API_KEY")
client = Groq(api_key=API_KEY, timeout=10) if API_KEY else None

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

ROUTER_SYSTEM = """You decide whether answering the user's latest line needs a web search.

Today is {today}. The user lives in {location}.

Call web_search only when a good answer needs current or specialised information. For anything else, such as small talk, reactions, opinions, general knowledge or questions about the conversation itself, reply briefly without calling it.

Recent conversation (oldest first):
{context}"""


def route(text, transcript):
    """Return a search query if Groq calls web_search, otherwise None."""
    if client is None:
        raise RuntimeError("GROQ_API_KEY is missing from .env")

    system = ROUTER_SYSTEM.format(
        today=f"{datetime.now():%A %d %B %Y}",
        location=LOCATION,
        context=format_context(transcript),
    )
    response = client.chat.completions.create(
        model=CLOUD_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": text},
        ],
        tools=[SEARCH_TOOL],
        tool_choice="auto",
        temperature=0,
    )

    message = response.choices[0].message
    if not message.tool_calls:
        return None
    args = json.loads(message.tool_calls[0].function.arguments)
    return args.get("query") or None
