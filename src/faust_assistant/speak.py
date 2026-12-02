import os
import numpy as np
import sounddevice as sd
from piper import PiperVoice

# speak.py is in src/faust_assistant/, so go up two folders to reach voices/
VOICE_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "voices", "en_GB-jenny_dioco-medium.onnx")
VOLUME = 0.6

def load_voice():
    print("Loading Piper voice")
    return PiperVoice.load(VOICE_PATH)


def speak(voice, text):
    
    text = text.replace("Faust", "Fowst")
    chunks = []
    for chunk in voice.synthesize(text):
        chunks.append(chunk.audio_float_array)

    audio = np.concatenate(chunks) * VOLUME
    sd.play(audio, voice.config.sample_rate)
    sd.wait()


if __name__ == "__main__":
    voice = load_voice()
    speak(voice, "Faust is ready.")