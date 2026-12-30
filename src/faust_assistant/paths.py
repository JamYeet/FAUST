"""Where FAUST's files live, both from source and as a packaged exe."""
import os
import sys
from pathlib import Path

PACKAGED = getattr(sys, "frozen", False)
BUNDLE_DIR = Path(sys._MEIPASS) if PACKAGED else Path(__file__).resolve().parents[2]
CONFIG_DIR = Path(os.getenv("APPDATA", Path.home())) / "FAUST"

LOG_DIR = (CONFIG_DIR if PACKAGED else BUNDLE_DIR) / "logs"
VOICE_PATH = BUNDLE_DIR / "voices" / "en_GB-jenny_dioco-medium.onnx"
ICON_PATH = BUNDLE_DIR / "assets" / "faust.ico"
