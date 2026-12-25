import threading


class FaustState:
    """Flags shared between the tray (main thread) and the assistant (background thread).

    threading.Event is thread-safe, so either side can set, clear or check a flag.
    """

    def __init__(self):
        self.stop = threading.Event()
        self.deafened = threading.Event()
        self.muted = threading.Event()
        self.ready = threading.Event()
        self.failed = threading.Event()
        self.speaking = threading.Event()
        self.interrupt = threading.Event()
        self.listen_until = 0.0
        self.speech = None
        self.stage = "starting"
        self.error = ""
        self.volume = 0.6  