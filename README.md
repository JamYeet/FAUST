# FAUST

![Tests](https://github.com/JamYeet/FAUST/actions/workflows/tests.yml/badge.svg)

**Faust Always Understands Small Talk**: an always-on, local voice assistant that only responds when you're talking to it.

Most voice assistants need a wake word. FAUST doesn't. She listens all the time and decides for herself whether you're speaking to her, staying quiet when you mutter at a game, talk to someone else, or mention her in passing, and answering when you actually address her.

[![Watch the FAUST demo](assets/demo-thumbnail.png)](https://youtu.be/TEeuKtnbaZM)

**[Download for Windows](https://github.com/JamYeet/FAUST/releases/latest)** · [Watch the demo](https://youtu.be/TEeuKtnbaZM)

## Features

- No wake word: she decides whether each line was meant for her
- Follow-ups without repeating her name
- A desktop orb and tray menu: deafen, mute, volume, settings and logs
- Click the orb to talk to her directly, or to interrupt her
- Live web search for current information (optional)
- Remembers what she overhears during a session, and saves lasting facts about you
- Speech-to-text, the judge and the voice run on your own computer

## Download

1. Install [Ollama](https://ollama.com), then run `ollama pull llama3.1:8b`.
2. Get `FAUST-windows.zip` from the [latest release](https://github.com/JamYeet/FAUST/releases/latest), unzip it and run `FAUST/FAUST.exe`.
3. Wait on the first run while the speech model (about 2.4 GB) downloads.

It runs on Windows 10 and should work on Windows 11, though only 10 has been tested. No Python is needed. Windows may warn that the app is unrecognised, because it isn't code signed. To add API keys, right-click the orb and choose **Settings**.

Searches for weather and other local things assume Sydney. To change that, edit `LOCATION` in `src/faust_assistant/lookup.py` and run from source.

## How it works

```
Microphone
   │
   ▼
Speech detection (Silero VAD)          finds where speech starts and stops
   │
   ▼
Transcription (Parakeet TDT 0.6B v2)   turns speech into text, locally on the CPU
   │
   ▼
Judge (Llama 3.1 8B via Ollama)        is the user talking to Faust? YES / NO / WAIT
   │
   ├── NO   → stays quiet, but keeps the line in her history as "overheard"
   ├── WAIT → the sentence sounds unfinished; waits for the rest, then judges again
   └── YES  ↓
Reply (in character)                   Faust's persona: dry, efficient, composed
   │     Groq gpt-oss-120b with a key, local Llama 3.1 8B without one or if Groq is unavailable
   │     searches the web (Tavily) first if the question needs current information
   ▼
Voice (Piper TTS)                      speaks each sentence as soon as it's ready
```

Listening, transcription and the judge run locally. With the optional keys, replies come from Groq and look-ups from Tavily, which send text off your computer (see [Privacy](#privacy)).

### The judge

The judge is the core of FAUST. It looks at the new sentence, the last few lines of conversation, and how long ago Faust last spoke, then decides:

- **Direct address vs. mentions:** "Faust, what's the time?" is for her. "I'm just talking to Faust, one sec" is not.
- **Follow-ups:** a short "Why?" right after she speaks is for her. The same "Why?" ten minutes later is not.
- **Misheard words:** Speech-to-text sometimes hears "fast" as "Faust". The judge checks whether the name actually makes sense in the sentence.
- **Unfinished sentences:** "Faust, what's the capital of…" makes her wait for the rest instead of replying to half a sentence.

There are no keyword rules. The code turns timing into words ("Faust last spoke: ...") and the model makes the call.

- **While she's talking:** what you say is judged and remembered, but not answered.
- **Orb:** click it to talk to her without the judge, or to interrupt her.

### Profile

FAUST saves lasting facts about you from what you say to her and uses them in replies. The judge doesn't use them yet.

### Live look-ups

Faust can't know today's weather or a game released last year, so the model writing the reply decides whether a question needs current or niche information (the local fallback uses a small router prompt for this). If it does, it writes a short search query using recent context, today's date and your location, and the top results are passed to Faust just for that reply.

In character, she doesn't "search the internet": like Faust in *Limbus Company*, she simply knows, because she draws on the Gesellschaft. If a look-up fails or isn't set up, she answers from her own knowledge.

- "Faust, what's the weather tomorrow?" → `Sydney weather forecast Wednesday 16 December`
- "What about Thursday?" → `Sydney weather forecast Thursday 17 December`
- "Faust, what's the capital of Australia?" → no look-up

### Speed

- Models are warmed up at startup, so the first reply isn't slowed by loading.
- Replies are streamed: Faust starts speaking her first sentence while the rest is still being written.
- With Groq, the first sentence usually arrives well under a second after the judge. A look-up adds about 1–3 s.
- The judge is much slower when a game or other app is using the GPU.

## Evaluation

The judge is measured on three labelled test sets, run against the local model:

| Test | What it covers | Right | False alarms | Misses |
|---|---|---|---|---|
| `tests/judge_test.py` | single lines graded from "not for her" to "for her" (clear cases scored) | 54 / 62 | 3 | 5 |
| `tests/session_test.py` | whole conversations (clear cases scored) | 45 / 57 | 10 | 2 |
| `tests/addressee_test.py` | direct address, mentions, self-talk, follow-ups, mishearings, unfinished sentences | 46 / 49 | 2 | 0 |

A false alarm is replying when not spoken to; a miss is ignoring you. The judge is deliberately tuned to lean towards replying, so false alarms are the more common mistake.

Model choice: on an early test set, Llama 3.2 3B scored 19/22 (with false alarms on open questions), while Llama 3.1 8B got every case right, so the 8B is used.

**Persona:** `tests/persona_test.py` runs 24 cases and flags known slip types: commenting on the user's message instead of replying, talking like a machine, asking what to talk about, claiming things she can't do, and formatting that doesn't work out loud. Last recorded results:

| Model | Runs per case | Clean replies |
|---|---|---|
| Local Llama 3.1 8B | 3 | **68 / 72** |
| Groq gpt-oss-120b (`--cloud`) | 1 | **21 / 24** |

The script only catches known wording, so the printed replies are worth reading too.

**Logs:** judge decisions, local replies and the console output are logged to `logs/`, so live mistakes can be traced and turned into test cases. The folder is gitignored, since it holds real conversations.

## Requirements

For running from source. The download needs the same, apart from Python.

- Windows 10 or 11 (tested on 10) with an NVIDIA GPU with 8 GB of VRAM (developed on an RTX 3070). The language model runs on the GPU, so other GPU-heavy apps such as games make her slower.
- Python 3.11
- [Ollama](https://ollama.com) with the `llama3.1:8b` model
- A microphone and **headphones** (on speakers, Faust can hear herself; see #7)
- Optional: a free [Groq](https://console.groq.com) API key for faster, better replies
- Optional: a free [Tavily](https://tavily.com) API key for live look-ups

## Run from source

```bash
git clone https://github.com/JamYeet/FAUST.git
cd FAUST
python -m venv .venv
source .venv/Scripts/activate        # Git Bash; on PowerShell: .venv\Scripts\Activate.ps1
pip install numpy sounddevice torch silero-vad "onnx-asr[cpu,hub]" ollama piper-tts tavily-python python-dotenv groq PySide6
ollama pull llama3.1:8b
```

Download a Piper voice into `voices/` (both files):

- `en_GB-jenny_dioco-medium.onnx`
- `en_GB-jenny_dioco-medium.onnx.json`

from [rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_GB/jenny_dioco/medium).

**API keys (optional):** add them through **Settings** in the orb or tray menu, which saves them to `%APPDATA%\FAUST\.env`, or create a file called `.env` in the project folder containing:

```
GROQ_API_KEY=your-key-here
TAVILY_API_KEY=your-key-here
```

Once the `%APPDATA%` file exists, it is used instead of the project one. `.env` is gitignored. Never commit or share your keys. Without them, FAUST runs locally, without look-ups.

The Parakeet speech model downloads automatically on the first run.

Then start Ollama and run:

```bash
python src/faust_assistant/app.py
```

Talk normally. Use her name to start a conversation; follow-ups right after she speaks don't need it.

## Build the exe

With the setup above done, including the voice files:

```bash
pip install pyinstaller
python build_exe.py
```

This creates `dist/FAUST/FAUST.exe`. Share the whole `dist/FAUST` folder. `assets/faust.ico` is used as its icon. No keys, logs or profile are bundled. The other computer still needs Ollama and the model, and the speech model (about 2.4 GB) downloads on the first run.

## Tests

```bash
python -m pytest tests/unit        # logic tests, no models needed (also run in CI)
python tests/judge_test.py         # judge on graded lines
python tests/session_test.py       # judge on whole conversations
python tests/addressee_test.py     # judge mistakes by type, speed
python tests/profile_test.py       # what gets saved to the profile
python tests/persona_test.py       # persona slips by type, 3 runs per case
python tests/lookup_test.py        # search decisions (needs a Groq key)
```

## Privacy

Audio never leaves your computer. Speech detection, transcription, the judge, the voice and the learning of your profile all run locally. What else is sent out depends on the keys you set up.

**With a Groq API key**, replies are written by Groq's `openai/gpt-oss-120b`. When Faust replies, Groq receives:

- what you said to her, and her replies, from the current session
- **lines she overheard that weren't said to her**, including anything you said to other people and anything else her microphone picked up
- the facts in your profile
- the current date and time, and your location (city)

Overheard lines are included so that she can refer back to them. They aren't sent the moment you say them, but they go along with her next reply. Keep this in mind if other people are nearby, or use **Deafen** so she stops listening.

**With a Tavily API key**, a question that needs current information also sends a short search query (for example `Sydney weather forecast Thursday 17 December`) to Tavily.

**Without a Groq key**, replies are written by the local model, and only Tavily search queries leave your computer. If Groq is unavailable, Faust falls back to the local model.

Your profile (`%APPDATA%\FAUST\profile.md`) and the logs (`logs/`, or `%APPDATA%\FAUST\logs` for the packaged app) are stored on your computer and contain what you've said, including overheard lines.

## Roadmap

- **v1: Working demo** ✅ (listening, transcription, judge, persona replies, voice, evaluation)
- **v2: Real assistant** ✅
  - Streaming replies and model warm-up
  - More accurate speech-to-text (Parakeet)
  - Groq replies and live look-ups
  - User profile
  - Desktop orb, tray app and a packaged `.exe` (#30)
  - Tests and CI (#10)
  - [Demo video](https://youtu.be/TEeuKtnbaZM) (#11)
- **Future:**
  - Let the judge use the profile
  - Memory of past conversations (#8)
  - Talking over her to interrupt (#7)
  - A better voice (#24)
  - Proactive help (#25)
  - Manual overrides (#6)
  - Persona and answer quality (#23, #38)

See the [issues](https://github.com/JamYeet/FAUST/issues) for details.

## Credits

Faust's name and personality are inspired by **Faust from *Limbus Company*** by Project Moon. FAUST is an independent fan project. It isn't affiliated with or endorsed by Project Moon, and it doesn't include any of the game's assets or dialogue.

Voice: [Jenny (Dioco)](https://github.com/dioco-group/jenny-tts-dataset), through Piper.

## License

FAUST's code is MIT licensed (see `LICENSE`). It installs third-party packages under their own licenses, including Piper TTS (GPL-3.0). The downloadable build includes Piper, so it is distributed under GPL-3.0.
