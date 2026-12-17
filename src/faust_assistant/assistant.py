# src/faust_assistant/assistant.py
import audio   # first: sets up the NVIDIA DLL paths before torch / Whisper load

import queue
import time
from collections import deque

import numpy as np
import sounddevice as sd
import torch
from silero_vad import load_silero_vad, VADIterator

from audio import SAMPLE_RATE, CHUNK, PRE_ROLL_CHUNKS, MIN_TOTAL_S, audio_q, callback, load_whisper, transcribe
from llm import stream_reply, warm_up
from speak import load_voice, speak
from addressee import judge
from lookup import lookup

JUDGE_CONTEXT_LINES = 10   # how many recent transcript lines the judge sees
MAX_WAIT_S = 1.5           # if they stop mid-thought, reply after this long anyway
MAX_WAITS = 3              # stop waiting after this many WAITs in a row


def respond(voice, history, transcript, text, state):
    t = time.perf_counter()
    sentences = []
    knowledge = lookup(text, transcript[-(JUDGE_CONTEXT_LINES + 1):-1])
    for sentence in stream_reply(history, text, knowledge):
        if state.stop.is_set():
            break                              # Quit was pressed mid-reply
        if not sentences:
            print(f"  [first sentence {time.perf_counter() - t:.2f} s]")
        print(f"FAUST: {sentence}")
        speak(voice, sentence, state.volume)
        sentences.append(sentence)

    reply = " ".join(sentences)
    transcript.append({"time": time.time(), "speaker": "faust", "text": reply, "addressed": None})
    return time.time()          # becomes the new last_reply_time


def overheard(history, text, reason):
    print(f"({reason})")
    history.append({"role": "user", "content": f"(Overheard, not said to Faust) {text}"})


def run(state):
    warm_up()
    vad_model = load_silero_vad()
    vad = VADIterator(vad_model, sampling_rate=SAMPLE_RATE, min_silence_duration_ms=300)
    whisper_model = load_whisper()
    voice = load_voice()
    state.ready.set()

    speaking = False
    chunks = []
    pre_roll = deque(maxlen=PRE_ROLL_CHUNKS)

    history = []            # only what she should see: what's said to her, overheard lines, her replies
    transcript = []         # everything heard and said (the judge sees the last few lines)
    last_reply_time = None
    pending_text = None     # unfinished sentence she's waiting on
    pending_since = None    # when she started waiting
    waits = 0

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32",
                        blocksize=CHUNK, callback=callback):
        print("Listening...")

        while not state.stop.is_set():
            try:
                chunk = audio_q.get(timeout=0.1)   # wake up regularly so Quit is noticed
            except queue.Empty:
                continue

            # Deafened: throw the audio away and forget any half-heard sentence
            if state.deafened.is_set():
                if speaking or pending_text or pre_roll:
                    vad.reset_states()
                    speaking, chunks, pending_text, waits = False, [], None, 0
                    pre_roll.clear()
                continue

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
                transcript.append({"time": time.time(), "speaker": "user",
                                   "text": text, "addressed": True})
                if state.muted.is_set():
                    overheard(history, text, "muted")
                else:
                    print("(they stopped, replying)")
                    last_reply_time = respond(voice, history, transcript, text, state)

            if result and 'end' in result:  # On end
                speaking = False
                pre_roll.clear()

                clip = np.concatenate(chunks)
                clip_length = len(clip) / SAMPLE_RATE

                if clip_length < MIN_TOTAL_S:
                    print("Ignored", round(clip_length, 2), "s length clip")
                    continue

                start = time.perf_counter()
                text = transcribe(whisper_model, clip)
                elapsed = time.perf_counter() - start

                if not text:
                    print(f"No speech detected ({elapsed:.2f} s)")
                    continue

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

                if addressed and not state.muted.is_set():
                    print(f"  [judge {judge_time:.2f} s]")
                    last_reply_time = respond(voice, history, transcript, text, state)
                elif addressed:
                    overheard(history, text, f"muted, not replying [judge {judge_time:.2f} s]")
                else:
                    overheard(history, text, f"not for Faust [judge {judge_time:.2f} s]")


if __name__ == "__main__":
    from state import FaustState
    run(FaustState())      # run without the tray, like before (Ctrl+C to stop)