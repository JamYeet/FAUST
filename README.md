# FAUST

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
Transcription (Whisper, small)       turns speech into text, locally on the GPU
   │
   ▼
Judge (Llama 3.1 8B via Ollama)      is the user talking to Faust? YES / NO / WAIT
   │
   ├── NO   → stays quiet, but keeps the line in her history as "overheard"
   ├── WAIT → the sentence sounds unfinished; waits for the rest, then judges again
   └── YES  ↓
Reply (Llama 3.1 8B, in character)   Faust's persona: dry, efficient, composed
   │
   ▼
Voice (Piper TTS)                    speaks the reply aloud
```

Everything runs locally. Nothing is sent to the cloud.

### The judge

The judge is the core of FAUST. It looks at the new sentence, the last few lines of conversation, and how long ago Faust last spoke, then decides:

- **Direct address vs. mentions:** "Faust, what's the time?" is for her. "I'm just talking to Faust, one sec" is not.
- **Follow-ups:** a short "Why?" right after she speaks is for her. The same "Why?" ten minutes later is not.
- **Misheard words:** Whisper sometimes hears "fast" as "Faust". The judge checks whether the name actually makes sense in the sentence.
- **Unfinished sentences:** "Faust, what's the capital of…" makes her wait for the rest instead of replying to half a sentence.

Anything with a clear rule, like timing, is decided in code. Only the judgement calls go to the language model.

## Evaluation

**Judge:** `tests/addressee_test.py` runs a labelled test set (direct address, mentions, other people's names, gaming self-talk, follow-ups at different delays, mishearings, unfinished sentences), and reports mistakes by type:

| Result | |
|---|---|
| Accuracy | **48 / 48** |
| False alarms (replies when not spoken to) | 0 |
| Misses (ignores the user) | 0 |
| Cut-offs (replies to half a sentence) | 0 |
| Average decision time | ~0.12 s |

Model choice: on the first test set, Llama 3.2 3B scored 19/22 (with false alarms on open questions), while Llama 3.1 8B got every case right, so the 8B is used for both the judge and replies.

**Persona:** `tests/persona_test.py` asks a fixed set of 10 questions (small talk, opinions, facts, made-up memories, staying in character, formatting, pushback), and the answers are scored against a character checklist.

These test sets are hand-written, plus cases taken from live sessions. A larger set from real speech is planned (#9).

## Requirements

- Windows with an NVIDIA GPU (developed on an RTX 3070, 8 GB)
- Python 3.11
- [Ollama](https://ollama.com) with the `llama3.1:8b` model
- A microphone and **headphones** (on speakers, Faust can hear herself; see #7)

## Setup

```bash
git clone https://github.com/JamYeet/FAUST.git
cd FAUST
python -m venv .venv
source .venv/Scripts/activate        # Git Bash; on PowerShell: .venv\Scripts\Activate.ps1
pip install numpy sounddevice torch silero-vad faster-whisper nvidia-cublas-cu12 nvidia-cudnn-cu12 ollama piper-tts
ollama pull llama3.1:8b
```

Download a Piper voice into `voices/` (both files):

- `en_GB-jenny_dioco-medium.onnx`
- `en_GB-jenny_dioco-medium.onnx.json`

from [rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_GB/jenny_dioco/medium).

## Run

Start Ollama, then:

```bash
python src/faust_assistant/audio.py
```

Talk normally. Use her name to start a conversation; follow-ups right after she speaks don't need it.

## Tests

```bash
python tests/addressee_test.py     # judge accuracy, mistakes by type, speed
python tests/persona_test.py       # persona answers to score by hand
```

## Roadmap

- **v1: Working demo** ✅ (listening, transcription, judge, persona replies, voice, evaluation)
- **v2: Real assistant** (in progress): streaming replies, interruptions, long-term memory, live look-ups, a better voice, a tray app with a mute toggle, and a packaged `.exe`

See the [issues](https://github.com/JamYeet/FAUST/issues) for details.

## Credits

Faust's name and personality are inspired by **Faust from *Limbus Company*** by Project Moon. FAUST is an independent fan project. It isn't affiliated with or endorsed by Project Moon, and it doesn't include any of the game's assets or dialogue.

## License

FAUST's code is MIT licensed (see `LICENSE`). It installs third-party packages under their own licenses, including Piper TTS (GPL-3.0).
