# FAUST

![Tests](https://github.com/JamYeet/FAUST/actions/workflows/tests.yml/badge.svg)

**Faust Always Understands Small Talk**: an always-on, local voice assistant that only responds when you're talking to it.

Most voice assistants need a wake word. FAUST doesn't. She listens all the time and decides for herself whether you're speaking to her, staying quiet when you mutter at a game, talk to someone else, or mention her in passing, and answering when you actually address her.

> 🎥 Demo video coming soon (#11).

## How it works

```
Microphone
   │
   ▼
Speech detection (Silero VAD)        finds where speech starts and stops
   │
   ▼
Transcription (Parakeet TDT 0.6B v2)   turns speech into text, locally on the CPU
   │
   ▼
Judge (Llama 3.1 8B via Ollama)      is the user talking to Faust? YES / NO / WAIT
   │
   ├── NO   → stays quiet, but keeps the line in her history as "overheard"
   ├── WAIT → the sentence sounds unfinished; waits for the rest, then judges again
   └── YES  ↓
Look-up router (Llama 3.1 8B)        does this need current or niche info? writes a search query
   │
   ├── needed → web search (Tavily), results given to Faust as her own knowledge
   ▼
Reply (Llama 3.1 8B, in character)   Faust's persona: dry, efficient, composed
   │                                 streamed sentence by sentence
   ▼
Voice (Piper TTS)                    speaks each sentence as soon as it's ready
```

Listening, transcription and the judge run locally. Optionally, replies can come from Groq and look-ups from Tavily, which send text off your computer (see [Privacy](#privacy)).

### The judge

The judge is the core of FAUST. It looks at the new sentence, the last few lines of conversation, and how long ago Faust last spoke, then decides:

- **Direct address vs. mentions:** "Faust, what's the time?" is for her. "I'm just talking to Faust, one sec" is not.
- **Follow-ups:** a short "Why?" right after she speaks is for her. The same "Why?" ten minutes later is not.
- **Misheard words:** Speech-to-text sometimes hears "fast" as "Faust". The judge checks whether the name actually makes sense in the sentence.
- **Unfinished sentences:** "Faust, what's the capital of…" makes her wait for the rest instead of replying to half a sentence.

Anything with a clear rule, like timing, is decided in code. Only the judgement calls go to the language model.

### Live look-ups

Faust can't know today's weather or a game released last year, so a small router decides whether a question needs current or niche information. If it does, the router writes a short search query (using recent context, today's date and your location), and the top results are passed to Faust just for that reply.

In character, she doesn't "search the internet": like Faust in *Limbus Company*, she simply knows, because she draws on the Gesellschaft. If a look-up fails or isn't set up, she answers from her own knowledge.

- "Faust, what's the weather tomorrow?" → `Sydney weather forecast Wednesday 16 December`
- "What about Thursday?" → `Sydney weather forecast Thursday 17 December`
- "Faust, what's the capital of Australia?" → no look-up

### Speed

- Models are warmed up at startup, so the first reply isn't slowed by loading.
- Replies are streamed: Faust starts speaking her first sentence (about 0.1–0.3 s after the judge) while the rest is still being written.
- A look-up adds about 1–2 s for the search.

## Evaluation

**Judge:** `tests/addressee_test.py` runs a labelled test set (direct address, mentions, other people's names, gaming self-talk, follow-ups at different delays, mishearings, unfinished sentences), and reports mistakes by type:

| Result | |
|---|---|
| Accuracy | **48 / 49** |
| False alarms (replies when not spoken to) | 0 |
| Misses (ignores the user) | 0 |
| Cut-offs (replies to half a sentence) | 0 |
| Slow (waits when it didn't need to) | 1 |

Model choice: on the first test set, Llama 3.2 3B scored 19/22 (with false alarms on open questions), while Llama 3.1 8B got every case right, so the 8B is used for the judge, the router and replies.

**Persona:** `tests/persona_test.py` runs 24 cases (taken from live sessions plus general questions), 3 times each since replies vary, and flags known slip types: commenting on the user's message instead of replying, talking like a machine, asking what to talk about, claiming things she can't do, and formatting that doesn't work out loud. Current result: **61 / 72** clean replies. Remaining slips are tracked in #23.

**Logs:** every reply is logged to `logs/` (one file per session) with the exact messages Faust saw, so live mistakes can be traced and turned into test cases. The folder is gitignored, since it holds real conversations.

## Requirements

- Windows with an NVIDIA GPU with 8 GB of VRAM (developed on an RTX 3070). The language model runs on the GPU, so other GPU-heavy apps such as games make her slower.
- Python 3.11
- [Ollama](https://ollama.com) with the `llama3.1:8b` model
- A microphone and **headphones** (on speakers, Faust can hear herself; see #7)
- Optional: a free [Tavily](https://tavily.com) API key for live look-ups

## Setup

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

**Live look-ups (optional):** create a file called `.env` in the project folder containing:

```
TAVILY_API_KEY=your-key-here
```

`.env` is gitignored. Never commit or share your key. Without a key, FAUST runs normally, just without look-ups.

The Parakeet speech model downloads automatically on the first run.

## Run

Start Ollama, then:

```bash
python src/faust_assistant/app.py
```

Talk normally. Use her name to start a conversation; follow-ups right after she speaks don't need it.

## Tests

```bash
python tests/addressee_test.py     # judge accuracy, mistakes by type, speed
python tests/persona_test.py       # persona slips by type, 3 runs per case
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
- **v2: Real assistant** (in progress)
  - ✅ Streaming replies and model warm-up
  - ✅ More accurate speech-to-text (Parakeet)
  - ✅ Live look-ups
  - Tests and CI (#10)
  - Tray app with a mute toggle, and a packaged `.exe` (#30)
  - Demo video (#11)
- **Future:** long-term memory and a user profile (#8), interruptions (#7), a better voice (#24), proactive help (#25), manual overrides (#6)

See the [issues](https://github.com/JamYeet/FAUST/issues) for details.

## Credits

Faust's name and personality are inspired by **Faust from *Limbus Company*** by Project Moon. FAUST is an independent fan project. It isn't affiliated with or endorsed by Project Moon, and it doesn't include any of the game's assets or dialogue.

## License

FAUST's code is MIT licensed (see `LICENSE`). It installs third-party packages under their own licenses, including Piper TTS (GPL-3.0).
