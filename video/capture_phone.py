"""Record the phone captures (R08ph, R09, R10, R11) on the `promo` emulator, or any device adb sees.

Assembled from the steps that worked when the first cut was made (they were run one by one then); this script
has not been run end to end yet, so watch the first run.

Before: the server runs with EBOOK_AUDIO_DATA=video/build/data and --advertise 10.0.2.2, and the whole book is
converted (see README). The emulator is booted:
    %LOCALAPPDATA%\\Android\\Sdk\\emulator\\emulator.exe -avd promo -no-snapshot -no-boot-anim -gpu host

    video\\.venv\\Scripts\\python video\\capture_phone.py              # install, pair, download, record all
    video\\.venv\\Scripts\\python video\\capture_phone.py --only R09   # re-record one (already paired)

The pairing link holds the token: it is typed into the app before any recording starts and is never saved.
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request

from env import APK, PORT
from phone import Recording, adb, find, key, sh, swipe, tap, tap_text

PKG = "app.ebookaudio"
# Fixed positions on a 1080x2400 screen (Pixel 7 AVD); text is found with tap_text where it moves.
REFRESH = (879, 219)      # library: refresh
FIRST_BOOK = (300, 540)   # library: first book
DOWNLOAD_ALL = (504, 828) # book: "Download 28 · …"
PLAY = (138, 828)         # book: Play
MINI_PLAYER = (300, 1980) # library: the mini player at the bottom
MENU = (1005, 219)        # player: ⋮
LOCK_PLAY = (933, 864)    # lock screen: play/pause on the media card


def wake() -> None:
    """Screenrecord fails on a dark screen: keep it on and wake it before every recording."""
    sh("settings put system screen_off_timeout 1800000")
    key(224, 1)


def setup() -> None:
    adb("install", "-r", str(APK))
    for perm in ("CAMERA", "POST_NOTIFICATIONS"):
        sh(f"pm grant {PKG} android.permission.{perm}")
    sh("locksettings set-disabled false")  # a swipe lock screen, so the media controls show there
    sh("cmd connectivity airplane-mode disable")
    wake()
    sh(f"monkey -p {PKG} -c android.intent.category.LAUNCHER 1")
    time.sleep(4)


def pair() -> None:
    """Paste the pairing link (the emulator's camera can't be aimed at the QR code). Nothing is recorded here."""
    info = json.load(urllib.request.urlopen(f"http://localhost:{PORT}/api/v1/info"))
    link = next(u["pair_url"] for u in info["urls"] if "10.0.2.2" in u["url"])
    if not tap_text("Pairing link", 1):
        raise SystemExit("The pairing screen isn't showing (already paired?). Use --only to skip pairing.")
    sh(f"input text '{link}'")  # single quotes: the device shell must not read # as a comment
    key(4, 1)  # hide the keyboard
    if not tap_text("Pair", 4):
        raise SystemExit("No Pair button")
    del link


def download() -> None:
    tap(*REFRESH, 3)
    tap(*FIRST_BOOK, 2)
    tap(*DOWNLOAD_ALL, 1)
    for _ in range(120):  # the button changes to "Delete from phone" once every chapter is on the phone
        time.sleep(3)
        if find("Delete from phone"):
            break
    tap(*PLAY, 3)
    tap(*MINI_PLAYER, 3)


def r08ph() -> None:
    wake()
    key(4, 1)  # back to the library
    with Recording("R08ph", 10):
        time.sleep(1.0)
        tap(*REFRESH, 3.5)  # the PC's library comes in


def r09() -> None:
    """Highlight following the voice, tap a later sentence, larger text, sleep timer to end of chapter."""
    wake()
    if tap_text("Ch. end", 1):  # a timer left from an earlier take
        tap_text("Turn off", 1)
    for _ in range(2):
        tap(*MENU, 0.8)
        tap_text("Smaller text", 0.8)
    for _ in range(4):
        key(89, 0.3)  # rewind to before the "Youth" heading
    time.sleep(1.5)
    with Recording("R09", 40):
        time.sleep(6)
        tap_text("Although there is little recorded", 5, at="start")
        tap(*MENU, 0.8); tap_text("Larger text", 1.2)
        tap(*MENU, 0.8); tap_text("Larger text", 3)
        tap_text("Sleep", 1.2)
        tap_text("End of this chapter", 3)


def r10() -> None:
    """Lock screen media controls: pause, play."""
    key(26, 2)
    key(224, 2)
    with Recording("R10", 20):
        time.sleep(3)
        tap(*LOCK_PLAY, 2.5)
        tap(*LOCK_PLAY, 4)
    swipe(540, 2000, 540, 700, 300, 2)  # unlock


def r11() -> None:
    """Airplane mode on, still playing."""
    wake()
    with Recording("R11", 25):
        time.sleep(2)
        swipe(540, 5, 540, 1300, 400, 1.5)
        swipe(540, 5, 540, 1300, 400, 1.5)
        sh("cmd connectivity airplane-mode enable")
        time.sleep(2.5)
        key(4, 1.5)
        time.sleep(5)
    sh("cmd connectivity airplane-mode disable")


SCENES = {"R08ph": r08ph, "R09": r09, "R10": r10, "R11": r11}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help=f"comma-separated scenes: {', '.join(SCENES)} (skips install and pairing)")
    args = ap.parse_args()
    if not args.only:
        setup()
        pair()
        r08ph()
        download()
    for name in (args.only.split(",") if args.only else ["R09", "R10", "R11"]):
        print(f"{name} ...")
        SCENES[name]()
