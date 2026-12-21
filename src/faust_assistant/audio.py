import os

def add_nvidia_dll_paths():
    try:
        import nvidia.cublas
        import nvidia.cudnn
    except ImportError:
        return  # packages not installed, e.g. on Linux/CPU — skip
    for pkg in (nvidia.cublas, nvidia.cudnn):
        bin_dir = os.path.join(list(pkg.__path__)[0], "bin")
        if os.path.isdir(bin_dir):
            os.add_dll_directory(bin_dir)                              # for Python's own loading
            os.environ["PATH"] = bin_dir + os.pathsep + os.environ["PATH"]  # for libraries loading DLLs themselves

add_nvidia_dll_paths() 

import queue
import numpy as np
import math

from faster_whisper import WhisperModel

# Constants
SAMPLE_RATE = 16000   # Silero VAD expects 16 kHz audio
CHUNK = 512           # Silero needs exactly 512 samples per chunk (~32 ms)
PRE_ROLL_MS = 300
PRE_ROLL_CHUNKS = math.ceil(PRE_ROLL_MS / (CHUNK / SAMPLE_RATE * 1000)) # 10
MIN_SPEECH_S = 0.2
LOGPROB_THRESHOLD = -0.8     # below this, Whisper is guessing (breaths become "Thank you", "You")
MIN_TOTAL_S = PRE_ROLL_CHUNKS * CHUNK / SAMPLE_RATE + MIN_SPEECH_S 
INITIAL_PROMPT = None
STT_ENGINE = "parakeet"                        # "parakeet" (CPU) or "whisper" (GPU)
PARAKEET_MODEL = "nemo-parakeet-tdt-0.6b-v2"   # English-only
MODEL_SIZE = "large-v3-turbo"
COMPUTE_TYPE = "int8_float16"


audio_q = queue.Queue()


def callback(indata, frames, time, status):
    audio_q.put(indata[:, 0].copy()) 

def load_stt():
    if STT_ENGINE == "parakeet":
        import onnx_asr
        print(f"Loading Parakeet model: {PARAKEET_MODEL}")
        model = onnx_asr.load_model(PARAKEET_MODEL)   # runs on the CPU, leaving the GPU for the judge
        transcribe(model, np.zeros(SAMPLE_RATE, dtype=np.float32))   # warm-up: 1 s of silence
        return model
    return load_whisper()


def load_whisper():
    print(f"Loading Whisper model: {MODEL_SIZE}")
    model = WhisperModel(MODEL_SIZE, device="cuda", compute_type=COMPUTE_TYPE)
    transcribe(model, np.zeros(SAMPLE_RATE, dtype=np.float32))   # warm-up: 1 s of silence
    return model


def transcribe(model, audio):
    if STT_ENGINE == "parakeet":
        return model.recognize(audio, sample_rate=SAMPLE_RATE).strip()

    segments, info = model.transcribe(audio, language="en", initial_prompt=INITIAL_PROMPT)
    joined = ""
    for s in segments:
        print(f"    [seg {s.text.strip()!r}: logprob={s.avg_logprob:.2f}]")
        if s.avg_logprob > LOGPROB_THRESHOLD:
            joined += s.text
    return joined.strip()