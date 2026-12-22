# src/faust_assistant/config.py
# Where FAUST keeps the user's settings, and the checks the setup window runs.
import json
import os
import urllib.request
from pathlib import Path

from dotenv import dotenv_values, set_key

from llm import MODEL   # the Llama model the judge and the fallback need

# %APPDATA%\FAUST\.env on Windows (falls back to the home folder elsewhere)
CONFIG_DIR = Path(os.getenv("APPDATA", Path.home())) / "FAUST"
ENV_PATH = CONFIG_DIR / ".env"
PROJECT_ENV = Path(__file__).resolve().parents[2] / ".env"   # the dev .env in the project folder

SETTING_KEYS = ["GROQ_API_KEY", "TAVILY_API_KEY"]
OLLAMA_URL = "http://localhost:11434/api/tags"


def load_settings():
    """Read the saved keys. Falls back to the project .env so the dev setup keeps working."""
    source = ENV_PATH if ENV_PATH.exists() else PROJECT_ENV
    values = dotenv_values(source) if source.exists() else {}
    return {key: values.get(key) or "" for key in SETTING_KEYS}


def save_settings(settings):
    """Write the keys to the FAUST folder in APPDATA (creates it the first time)."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    ENV_PATH.touch(exist_ok=True)
    for key in SETTING_KEYS:
        set_key(str(ENV_PATH), key, settings.get(key, ""))


def check_ollama():
    """Return (running, has_model). Never raises: a failure just means not running."""
    try:
        with urllib.request.urlopen(OLLAMA_URL, timeout=2) as response:
            models = json.load(response).get("models", [])
    except Exception:
        return False, False
    names = [m.get("name", "") for m in models]
    return True, MODEL in names


def test_groq_key(key):
    """One tiny call (lists models, costs no tokens). True if Groq accepts the key."""
    if not key:
        return False
    try:
        from groq import Groq
        Groq(api_key=key, timeout=5, max_retries=0).models.list()
        return True
    except Exception:
        return False
