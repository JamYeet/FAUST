import queue
import numpy as np
import math

SAMPLE_RATE = 16000
CHUNK = 512
PRE_ROLL_MS = 300
PRE_ROLL_CHUNKS = math.ceil(PRE_ROLL_MS / (CHUNK / SAMPLE_RATE * 1000))
MIN_SPEECH_S = 0.2
MIN_TOTAL_S = PRE_ROLL_CHUNKS * CHUNK / SAMPLE_RATE + MIN_SPEECH_S 
PARAKEET_MODEL = "nemo-parakeet-tdt-0.6b-v2"

audio_q = queue.Queue()


def callback(indata, frames, time, status, replying=False):
    audio_q.put((indata[:, 0].copy(), replying)) 


def load_stt():
    import onnx_asr
    print(f"Loading Parakeet model: {PARAKEET_MODEL}")
    model = onnx_asr.load_model(PARAKEET_MODEL)
    transcribe(model, np.zeros(SAMPLE_RATE, dtype=np.float32))
    return model


def transcribe(model, audio):
    return model.recognize(audio, sample_rate=SAMPLE_RATE).strip()
