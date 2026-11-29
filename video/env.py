"""Shared paths and the environment for running the epub2ear app without writing into its repo.

The app repo (EPUB2EAR) is read-only from here: its server runs with EBOOK_AUDIO_DATA in video/build/data, no .pyc
files, and Hugging Face offline, so every file it writes lands in this repo's build folder.
"""
from __future__ import annotations

import os
from pathlib import Path

VIDEO = Path(__file__).resolve().parent
REPO = VIDEO.parent
BUILD = VIDEO / "build"
CAPS = BUILD / "caps"  # raw recordings, R01.mp4 ... (English UI; also the language-neutral ones)
CAPS_ZH = BUILD / "caps_zh"  # recordings with the UI in Simplified Chinese, for the Bilibili cut
DATA = BUILD / "data"  # the server's library, drafts, cache and token
BOOK = BUILD / "book" / "niccolo-machiavelli_the-prince_w-k-marriott.epub"
OUT = REPO / "out"

EPUB2EAR = Path(os.environ.get("EPUB2EAR_REPO", r"E:\Project\ebook-convert-to-audio"))
APP_PY = EPUB2EAR / ".venv" / "Scripts" / "python.exe"
APK = EPUB2EAR / "android" / "app" / "build" / "outputs" / "apk" / "release" / "app-release.apk"
SDK = Path(os.environ.get("ANDROID_SDK_ROOT") or Path(os.environ["LOCALAPPDATA"]) / "Android" / "Sdk")
ADB = SDK / "platform-tools" / "adb.exe"
EMULATOR = SDK / "emulator" / "emulator.exe"
PORT = int(os.environ.get("EPUB2EAR_PORT", "8010"))  # not 8000: keep clear of a server someone else is running


def app_env(**extra: str) -> dict[str, str]:
    """Environment for running the app's Python without touching its repo."""
    env = dict(os.environ)
    env.update(EBOOK_AUDIO_DATA=str(DATA), PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1",
               TRANSFORMERS_OFFLINE="1", PYTHONIOENCODING="utf-8", **extra)
    return env
