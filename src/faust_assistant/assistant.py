import audio   # first: sets up the NVIDIA DLL paths before torch / Whisper load

import queue
import threading
import time
from collections import deque

import numpy as np
import sounddevice as sd
import torch
from silero_vad import load_silero_vad, VADIterator

from audio import SAMPLE_RATE, CHUNK, PRE_ROLL_CHUNKS, MIN_TOTAL_S, audio_q, callback, load_stt, transcribe
import cloud
from llm import warm_up, stream_reply as local_stream_reply
from lookup import lookup
from speak import load_voice, speak
from addressee import REPLY_AT, addressed_confidence, judge_with_confidence, fix_name, log_judgement
from user_profile import profile_note, update_profile

JUDGE_CONTEXT_LINES = 10
MAX_WAIT_S = 1.5
MAX_WAITS = 3
CLOUD_COOLDOWN_S = 60

PROFILE_AFTER_S = 30       # quiet this long, then learn from what was said to her

cloud_off_until = 0


def reply_sentences(history, transcript, text):
    """Groq first; the original local path if Groq is unavailable."""
    global cloud_off_until
    if time.time() >= cloud_off_until:
        spoken = []
        try:
            for sentence in cloud.stream_reply(history, text):
                spoken.append(sentence)
                yield sentence
            return
        except Exception as e:
            if "rate_limit" in str(e):
                response = getattr(e, "response", None)
                wait = float(response.headers.get("retry-after", CLOUD_COOLDOWN_S)) if response is not None else CLOUD_COOLDOWN_S
                cloud_off_until = time.time() + wait
            print(f"  [cloud unavailable: {type(e).__name__}, using local]")
            if spoken:
                history.append({"role": "assistant", "content": " ".join(spoken)})
                return
            history.pop()                    # cloud already added the user line

    knowledge = lookup(text, transcript[-(JUDGE_CONTEXT_LINES + 1):-1])
    yield from local_stream_reply(history, text, knowledge, profile_note())


def respond(voice, history, transcript, text, state):
    t = time.perf_counter()
    sentences = []
    state.interrupt.clear()
    state.speaking.set()
    try:
        for sentence in reply_sentences(history, transcript, text):
            if state.stop.is_set() or state.interrupt.is_set():
                break
            if not sentences:
                print(f"  [first sentence {time.perf_counter() - t:.2f} s]")
            print(f"FAUST: {sentence}")
            speak(voice, sentence, state.volume, state)
            sentences.append(sentence)
    finally:
        state.speaking.clear()
    if state.interrupt.is_set():
        print("  [interrupted]")
        log_judgement(text, [], None, "INTERRUPTED", "interrupted")
        state.interrupt.clear()

    reply = " ".join(sentences)
    transcript.append({"time": time.time(), "speaker": "faust", "text": reply, "addressed": None})
    return time.time()


def overheard(history, text, reason):
    print(f"({reason})")
    history.append({"role": "user", "content": f"(Overheard, not said to Faust) {text}"})


def remember(history, transcript, unlearned, text, seconds_since_reply):
    """Said while she was replying: judged and remembered, never answered."""
    context = transcript[-JUDGE_CONTEXT_LINES:]
    confidence = addressed_confidence(text, context, seconds_since_reply)
    addressed = confidence >= REPLY_AT
    log_judgement(text, context, seconds_since_reply, "YES" if addressed else "NO", "while replying", confidence)
    transcript.append({"time": time.time(), "speaker": "user", "text": text, "addressed": addressed})

    reason = f"said while she was talking [{confidence:.0%}]"
    if addressed:
        unlearned.append((time.time(), text))
        history.append({"role": "user", "content": text})
        print(f"({reason}, remembered)")
    else:
        overheard(history, text, f"{reason}, not for Faust")


def learn(lines):
    try:
        update_profile(lines)
    except Exception as e:
        print(f"  [profile not updated: {type(e).__name__}]")


def run(state):
    warm_up()
    vad_model = load_silero_vad()
    vad = VADIterator(vad_model, sampling_rate=SAMPLE_RATE, min_silence_duration_ms=300)
    stt_model = load_stt()
    voice = load_voice()
    state.ready.set()

    speaking = False
    chunks = []
    said_over_her = False
    pre_roll = deque(maxlen=PRE_ROLL_CHUNKS)

    history = []            # only what she should see: what's said to her, overheard lines, her replies
    transcript = []         # everything heard and said (the judge sees the last few lines)
    last_reply_time = None
    pending_text = None
    pending_since = None
    waits = 0
    unlearned = []          # lines said to her that the profile hasn't seen yet
    learner = None

    def capture(*args):
        callback(*args, replying=state.speaking.is_set())

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32",
                        blocksize=CHUNK, callback=capture):
        print("Listening...")

        while not state.stop.is_set():
            if (unlearned and not speaking and not pending_text
                    and time.time() - unlearned[-1][0] > PROFILE_AFTER_S
                    and not (learner and learner.is_alive())):
                learner = threading.Thread(target=learn, args=([line for _, line in unlearned],), daemon=True)
                learner.start()
                unlearned = []

            try:
                chunk, replying = audio_q.get(timeout=0.1)
            except queue.Empty:
                continue

            if state.deafened.is_set():
                if speaking or pending_text or pre_roll:
                    vad.reset_states()
                    speaking, chunks, pending_text, waits = False, [], None, 0
                    pre_roll.clear()
                continue

            result = vad(torch.from_numpy(chunk))

            if result and 'start' in result:
                speaking = True
                said_over_her = replying
                chunks = list(pre_roll)
                print("Speech started")

            if speaking:
                chunks.append(chunk)
            else:
                pre_roll.append(chunk)

            if pending_text and not speaking and time.time() - pending_since > MAX_WAIT_S:
                text = pending_text
                pending_text, waits = None, 0
                transcript.append({"time": time.time(), "speaker": "user",
                                   "text": text, "addressed": True})
                unlearned.append((time.time(), text))
                if state.muted.is_set():
                    overheard(history, text, "muted")
                else:
                    print("(they stopped, replying)")
                    last_reply_time = respond(voice, history, transcript, text, state)

            if result and 'end' in result:
                speaking = False
                pre_roll.clear()

                clip = np.concatenate(chunks)
                clip_length = len(clip) / SAMPLE_RATE

                if clip_length < MIN_TOTAL_S:
                    print("Ignored", round(clip_length, 2), "s length clip")
                    continue

                start = time.perf_counter()
                text = fix_name(transcribe(stt_model, clip))
                elapsed = time.perf_counter() - start

                if not text:
                    print(f"No speech detected ({elapsed:.2f} s)")
                    continue

                print(f"You said: {text} ({elapsed:.2f} s)")

                if said_over_her:
                    since = None if last_reply_time is None else time.time() - last_reply_time
                    remember(history, transcript, unlearned, text, since)
                    continue

                if pending_text:
                    text = pending_text + " " + text

                if last_reply_time is None:
                    seconds_since_reply = None
                else:
                    seconds_since_reply = time.time() - last_reply_time

                t = time.perf_counter()
                context = transcript[-JUDGE_CONTEXT_LINES:]
                if time.time() < state.listen_until:
                    state.listen_until = 0.0
                    decision, source, confidence = "YES", "orb", 1.0
                    print("  [orb: talking to Faust]")
                else:
                    decision, confidence = judge_with_confidence(text, context, seconds_since_reply)
                    source = "judge"
                judge_time = time.perf_counter() - t
                log_judgement(text, context, seconds_since_reply, decision, source, confidence)

                if decision == "WAIT" and waits < MAX_WAITS:
                    pending_text, pending_since = text, time.time()
                    waits += 1
                    print(f"(waiting for more...) [judge {judge_time:.2f} s, {confidence:.0%}]")
                    continue

                pending_text, waits = None, 0
                addressed = decision != "NO"      # a WAIT at the limit counts as YES
                transcript.append({"time": time.time(), "speaker": "user",
                                   "text": text, "addressed": addressed})
                if addressed:
                    unlearned.append((time.time(), text))

                if addressed and not state.muted.is_set():
                    print(f"  [judge {judge_time:.2f} s, {confidence:.0%}]")
                    last_reply_time = respond(voice, history, transcript, text, state)
                elif addressed:
                    overheard(history, text, f"muted, not replying [judge {judge_time:.2f} s, {confidence:.0%}]")
                else:
                    overheard(history, text, f"not for Faust [judge {judge_time:.2f} s, {confidence:.0%}]")


if __name__ == "__main__":
    from state import FaustState
    run(FaustState())