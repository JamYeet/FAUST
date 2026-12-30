"""Build FAUST into dist/FAUST/FAUST.exe: python build_exe.py"""
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "src" / "faust_assistant"
VOICE = "en_GB-jenny_dioco-medium.onnx"
VOICE_FILES = [ROOT / "voices" / VOICE, ROOT / "voices" / f"{VOICE}.json"]

missing = [str(path) for path in VOICE_FILES if not path.exists()]
if missing:
    raise SystemExit(f"Download the Piper voice first, missing: {', '.join(missing)}")

args = [str(SOURCE / "app.py"), "--name", "FAUST", "--onedir", "--console", "--noconfirm",
        "--paths", str(SOURCE), "--icon", str(ROOT / "assets" / "faust.ico"),
        "--distpath", str(ROOT / "dist"), "--workpath", str(ROOT / "build"), "--specpath", str(ROOT / "build")]
for path in VOICE_FILES:
    args += ["--add-data", f"{path};voices"]
args += ["--add-data", f"{ROOT / 'assets' / 'faust.ico'};assets"]
for package in ("silero_vad", "piper", "onnx_asr"):
    args += ["--collect-data", package]
for distribution in ("onnx-asr", "silero-vad"):
    args += ["--copy-metadata", distribution]
for unused in ("faster_whisper", "ctranslate2", "nvidia"):
    args += ["--exclude-module", unused]

PyInstaller.__main__.run(args)
