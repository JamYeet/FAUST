import json
import urllib.request

from dotenv import dotenv_values, set_key

from llm import MODEL
from paths import BUNDLE_DIR, CONFIG_DIR

ENV_PATH = CONFIG_DIR / ".env"
PROJECT_ENV = BUNDLE_DIR / ".env"

SETTING_KEYS = ["GROQ_API_KEY", "TAVILY_API_KEY"]
OLLAMA_URL = "http://localhost:11434/api/tags"
TAVILY_USAGE_URL = "https://api.tavily.com/usage"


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


def test_tavily_key(key):
    """Reads the account's usage rather than running a search. True if Tavily accepts the key."""
    if not key:
        return False
    try:
        request = urllib.request.Request(TAVILY_USAGE_URL, headers={"Authorization": f"Bearer {key}"})
        with urllib.request.urlopen(request, timeout=5):
            return True
    except Exception:
        return False
