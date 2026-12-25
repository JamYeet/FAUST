"""Keeps everything FAUST prints in a log file, so a failure can be read without a console."""
import ctypes
import faulthandler
import sys
import traceback

from paths import LOG_DIR

APP_LOG = LOG_DIR / "app.log"
PREVIOUS_LOG = LOG_DIR / "app.previous.log"


class Tee:
    def __init__(self, console, file):
        self.console = console
        self.file = file

    def write(self, text):
        self.file.write(text)
        if self.console is not None:
            try:
                self.console.write(text)
            except (OSError, UnicodeError):
                pass
        return len(text)

    def flush(self):
        self.file.flush()
        if self.console is not None:
            try:
                self.console.flush()
            except OSError:
                pass

    def __getattr__(self, name):
        return getattr(self.console if self.console is not None else self.file, name)


def start():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    mode = "w"
    try:
        if APP_LOG.exists():
            APP_LOG.replace(PREVIOUS_LOG)
    except OSError:
        mode = "a"
    file = open(APP_LOG, mode, encoding="utf-8", errors="replace", buffering=1)
    faulthandler.enable(file)
    sys.stdout = Tee(sys.__stdout__, file)
    sys.stderr = Tee(sys.__stderr__, file)


def fatal(error):
    """For failures before the tray icon exists."""
    traceback.print_exc()
    message = f"FAUST couldn't start.\n\n{type(error).__name__}: {error}\n\nDetails are in:\n{APP_LOG}"
    ctypes.windll.user32.MessageBoxW(None, message, "FAUST", 0x10)
    sys.exit(1)
