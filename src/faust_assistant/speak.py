import os
import random
import time
import numpy as np
import sounddevice as sd
from piper import PiperVoice

VOICE_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "voices", "en_GB-jenny_dioco-medium.onnx")
VOLUME = 0.6
PAUSE_MIN = 0.3  
PAUSE_MAX = 1.0 
BREATH_MIN = 0.2   # pause after each sentence (seconds)
BREATH_MAX = 0.5

def load_voice():
    print("Loading Piper voice")
    return PiperVoice.load(VOICE_PATH)


def synthesize_piece(voice, text):
    chunks = []
    for chunk in voice.synthesize(text):
        chunks.append(chunk.audio_float_array)
    return np.concatenate(chunks)


def speak(voice, text, volume=VOLUME, state=None):
    text = text.replace("Faust", "Fowst")
    text = text.replace("…", "...")

    pieces = [p for p in text.split("...") if p.strip()]
    
    if not pieces:
        return
    
    
    sample_rate = voice.config.sample_rate

    audio_parts = []
    for i, piece in enumerate(pieces):
        audio_parts.append(synthesize_piece(voice, piece))

        if i < len(pieces) - 1:
            pause = random.uniform(PAUSE_MIN, PAUSE_MAX)
            audio_parts.append(np.zeros(int(sample_rate * pause), dtype=np.float32))
            
    breath = random.uniform(BREATH_MIN, BREATH_MAX)
    audio_parts.append(np.zeros(int(sample_rate * breath), dtype=np.float32))

    audio = np.concatenate(audio_parts) * volume

    if state is not None:
        state.speech = (audio, sample_rate, time.perf_counter())   # the orb pulses from this
    try:
        sd.play(audio, sample_rate)
        sd.wait()
    finally:
        if state is not None:
            state.speech = None


if __name__ == "__main__":
    voice = load_voice()
    speak(voice, "A decision to do nothing, it seems. That's... acceptable.")