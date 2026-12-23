import threading


class FaustState:
    """Flags shared between the tray (main thread) and the assistant (background thread).

    threading.Event is thread-safe, so either side can set, clear or check a flag.
    """

    def __init__(self):
        self.stop = threading.Event()
        self.deafened = threading.Event()   # Deafen Faust: mic input is thrown away, nothing transcribed
        self.muted = threading.Event()      # Mute Faust: she still hears, but never replies
        self.ready = threading.Event()
        self.failed = threading.Event()
        self.speaking = threading.Event()
        self.interrupt = threading.Event()  # orb click while she's replying: stop her
        self.listen_until = 0.0             # orb click: until this time, her next line skips the judge
        self.speech = None                  # (audio, sample_rate, start_time) of the sentence playing now, for the orb
        self.volume = 0.6  