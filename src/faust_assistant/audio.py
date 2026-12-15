import os
from lookup import lookup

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
import sounddevice as sd
import torch
import math
import time

from silero_vad import load_silero_vad, VADIterator
from faster_whisper import WhisperModel
from collections import deque
from llm import generate_reply, stream_reply, warm_up
from speak import load_voice, speak
from addressee import judge

# Constants
SAMPLE_RATE = 16000   # Silero VAD expects 16 kHz audio
CHUNK = 512           # Silero needs exactly 512 samples per chunk (~32 ms)
PRE_ROLL_MS = 300
PRE_ROLL_CHUNKS = math.ceil(PRE_ROLL_MS / (CHUNK / SAMPLE_RATE * 1000)) # 10
MIN_SPEECH_S = 0.2
NO_SPEECH_THRESHOLD = 0.6
MIN_TOTAL_S = PRE_ROLL_CHUNKS * CHUNK / SAMPLE_RATE + MIN_SPEECH_S 
INITIAL_PROMPT = "Hey Faust, what's the time?"
MODEL_SIZE = "large-v3-turbo"
COMPUTE_TYPE = "int8_float16"
JUDGE_CONTEXT_LINES = 10   # how many recent transcript lines the judge sees
MAX_WAIT_S = 1.5    # if they stop mid-thought, reply after this long anyway
MAX_WAITS = 3       # stop waiting after this many WAITs in a row


audio_q = queue.Queue()


def callback(indata, frames, time, status):
    audio_q.put(indata[:, 0].copy()) 

def load_whisper():
    print(f"Loading Whisper model: {MODEL_SIZE}")
    model = WhisperModel(MODEL_SIZE, device="cuda", compute_type=COMPUTE_TYPE)
    transcribe(model, np.zeros(SAMPLE_RATE, dtype=np.float32))   # warm-up: 1 s of silence
    return model


def transcribe(model, audio):
    segments, info = model.transcribe(audio, language="en", initial_prompt=INITIAL_PROMPT)
    joined = ""
    for s in segments:
        if s.no_speech_prob < NO_SPEECH_THRESHOLD:
            joined += s.text 
    return joined.strip()             

def respond(voice, history, transcript, text):
    t = time.perf_counter()
    sentences = []
    knowledge = lookup(text, transcript[-(JUDGE_CONTEXT_LINES + 1):-1])
    for sentence in stream_reply(history, text, knowledge):
        if not sentences:
            print(f"  [first sentence {time.perf_counter() - t:.2f} s]")
        print(f"FAUST: {sentence}")
        speak(voice, sentence)
        sentences.append(sentence)

    reply = " ".join(sentences)
    transcript.append({"time": time.time(), "speaker": "faust", "text": reply, "addressed": None})
    return time.time()          # becomes the new last_reply_time

def main():
    warm_up()
    vad_model = load_silero_vad()
    vad = VADIterator(vad_model, sampling_rate=SAMPLE_RATE, min_silence_duration_ms=300)
    whisper_model = load_whisper()
    voice = load_voice()

    speaking = False
    chunks = []
    pre_roll = deque(maxlen=PRE_ROLL_CHUNKS)

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32",
                        blocksize=CHUNK, callback=callback):
        print("Listening... (Ctrl+C to stop)")
        history = []            # only what she should see: what's said to her, overheard lines, her replies
        transcript = []         # everything heard and said (the judge sees the last few lines)
        last_reply_time = None
        pending_text = None     # unfinished sentence she's waiting on
        pending_since = None    # when she started waiting
        waits = 0

        while True:
            chunk = audio_q.get()
            result = vad(torch.from_numpy(chunk))

            if result and 'start' in result:  # On start
                speaking = True
                chunks = list(pre_roll)
                print("Speech started")

            if speaking:
                chunks.append(chunk)
            else:
                pre_roll.append(chunk)

            # They trailed off mid-sentence and stopped: reply to what we have
            if pending_text and not speaking and time.time() - pending_since > MAX_WAIT_S:
                text = pending_text
                pending_text, waits = None, 0
                print("(they stopped, replying)")
                transcript.append({"time": time.time(), "speaker": "user",
                                   "text": text, "addressed": True})
                last_reply_time = respond(voice, history, transcript, text)

            if result and 'end' in result:  # On end
                speaking = False
                pre_roll.clear()

                audio = np.concatenate(chunks)
                audio_length = len(audio) / SAMPLE_RATE

                if audio_length < MIN_TOTAL_S:
                    print("Ignored", round(audio_length, 2), "s length clip")
                    continue

                start = time.perf_counter()
                text = transcribe(whisper_model, audio)
                elapsed = time.perf_counter() - start

                if not text:
                    print(f"No speech detected ({elapsed:.2f} s)")
                else:
                    print(f"You said: {text} ({elapsed:.2f} s)")

                    if pending_text:
                        text = pending_text + " " + text

                    if last_reply_time is None:
                        seconds_since_reply = None
                    else:
                        seconds_since_reply = time.time() - last_reply_time

                    t = time.perf_counter()
                    decision = judge(text, transcript[-JUDGE_CONTEXT_LINES:], seconds_since_reply)
                    judge_time = time.perf_counter() - t

                    if decision == "WAIT" and waits < MAX_WAITS:
                        pending_text, pending_since = text, time.time()
                        waits += 1
                        print(f"(waiting for more...) [judge {judge_time:.2f} s]")
                        continue

                    pending_text, waits = None, 0
                    addressed = decision != "NO"      # a WAIT at the limit counts as YES
                    transcript.append({"time": time.time(), "speaker": "user",
                                       "text": text, "addressed": addressed})

                    if addressed:
                        print(f"  [judge {judge_time:.2f} s]")
                        last_reply_time = respond(voice, history, transcript, text)
                    else:
                        print(f"(not for Faust) [judge {judge_time:.2f} s]")
                        history.append({"role": "user",
                                        "content": f"(Overheard, not said to Faust) {text}"})


if __name__ == "__main__":
    main()