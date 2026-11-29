"""Record the phone captures (R08ph, R09, R10, R11) on the `promo` emulator, or any device adb sees.

English (YouTube cut, into build/caps) or Simplified Chinese (Bilibili cut, into build/caps_zh). The Chinese run was
made with this script step by step; the English steps worked one by one when the first cut was made, but haven't been
run end to end through this script, so watch the first run.

Before: the server runs with EBOOK_AUDIO_DATA=video/build/data and --advertise 10.0.2.2, and the demo book is converted
(English: the whole book, see README; Chinese: `load_book.py build/book_zh/nahan.epub --voice zf_001 --chapters 1-3`).
The emulator is booted:
    %LOCALAPPDATA%\\Android\\Sdk\\emulator\\emulator.exe -avd promo -no-snapshot-save -no-boot-anim -gpu host
For Chinese, set the phone's language first (the AOSP image allows adb root):
    adb root & adb shell "setprop persist.sys.locale zh-Hans-CN; setprop ctl.restart zygote"

    video\\.venv\\Scripts\\python video\\capture_phone.py --lang zh             # reset app, pair, download, record all
    video\\.venv\\Scripts\\python video\\capture_phone.py --lang zh --only R09  # re-record one (already set up)

The pairing link holds the token: it is typed into the app before any recording starts and is never saved.
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request

from env import APK, CAPS, CAPS_ZH, PORT
from phone import Recording, adb, find, key, sh, swipe, tap, tap_text

PKG = "app.ebookaudio"
# Fixed positions on a 1080x2400 screen (Pixel 7 AVD); text is found with tap_text where it moves.
REFRESH = (879, 219)      # library: refresh
MINI_PLAYER = (300, 1965) # library: the mini player at the bottom
MENU = (1005, 219)        # player: ⋮
LOCK_PLAY = (933, 864)    # lock screen: play/pause on the media card

# The app's own strings (android/app/src/main/res/values*/strings.xml) and where each book's demo happens.
LANGS = {
    "en": dict(caps=CAPS, pair_link="Pairing link", pair="Pair", on_pc="On the PC", download="Download ",
               downloaded="Delete from phone", play="Play", smaller="Smaller text", larger="Larger text",
               sleep="Sleep", end_of_chapter="End of this chapter", timer_on="Ch. end", turn_off="Turn off",
               chapter=None, from_start=False, jump="Although there is little recorded"),
    "zh": dict(caps=CAPS_ZH, pair_link="配对链接", pair="配对", on_pc="电脑上", download="下载 ",
               downloaded="从手机删除", play="播放", smaller="缩小文字", larger="放大文字",
               sleep="定时", end_of_chapter="播完本章", timer_on="本章末", turn_off="关闭",
               chapter="狂人日记", from_start=True, jump="今天晚上，很好的月光"),
}
S = LANGS["en"]


def wake() -> None:
    """Screenrecord fails on a dark screen: keep it on and wake it before every recording."""
    sh("settings put system screen_off_timeout 1800000")
    key(224, 1)


def setup() -> None:
    adb("install", "-r", str(APK))
    sh(f"pm clear {PKG}")  # forget an earlier pairing and downloads
    for perm in ("CAMERA", "POST_NOTIFICATIONS"):
        sh(f"pm grant {PKG} android.permission.{perm}")
    sh("locksettings set-disabled false")  # a swipe lock screen, so the media controls show there
    sh("cmd connectivity airplane-mode disable")
    wake()
    key(82, 1)  # unlock
    sh(f"monkey -p {PKG} -c android.intent.category.LAUNCHER 1")
    time.sleep(4)


def pair() -> None:
    """Paste the pairing link (the emulator's camera can't be aimed at the QR code). Nothing is recorded here."""
    info = json.load(urllib.request.urlopen(f"http://localhost:{PORT}/api/v1/info"))
    link = next(u["pair_url"] for u in info["urls"] if "10.0.2.2" in u["url"])
    if not tap_text(S["pair_link"], 1, exact=True):
        raise SystemExit("The pairing screen isn't showing (already paired?). Use --only to skip pairing.")
    sh(f"input text '{link}'")  # single quotes: the device shell must not read # as a comment
    del link
    key(4, 1)  # hide the keyboard
    if not tap_text(S["pair"], 5, exact=True):
        raise SystemExit("No Pair button")


def download() -> None:
    tap_text(S["on_pc"], 1)
    tap(*REFRESH, 3)
    tap(300, 540, 2)  # the first book
    if not tap_text(S["download"], 1):
        raise SystemExit("No Download button: is the book converted?")
    for _ in range(120):  # the button changes to "Delete from phone" once every chapter is on the phone
        time.sleep(3)
        if find(S["downloaded"]):
            break
    if S["chapter"]:
        tap_text(S["chapter"], 3)  # plays from that chapter
    else:
        tap_text(S["play"], 3, exact=True)
    tap(*MINI_PLAYER, 3)


def position() -> float:
    """The player's elapsed time in seconds, read off the screen (the first m:ss on it)."""
    sh("uiautomator dump /sdcard/ui.xml")
    m = re.search(r'text="(\d+):(\d\d)"', sh("cat /sdcard/ui.xml"))
    return int(m.group(1)) * 60 + int(m.group(2)) if m else 0.0


def to_chapter_start() -> None:
    for _ in range(60):
        if position() <= 3:
            return
        key(89, 0.2)  # media rewind (the player's back-10-seconds)


def r08ph() -> None:
    """The PC's library on the phone, refreshed."""
    wake()
    key(4, 1)  # back to the library
    with Recording("R08ph", 10, S["caps"]):
        time.sleep(1.0)
        tap_text(S["on_pc"], 1.5)  # the PC's library tab
        tap(*REFRESH, 3.5)
    tap(*MINI_PLAYER, 2)  # back to the player


def r09() -> None:
    """Highlight following the voice, tap a later sentence, larger text, sleep timer to end of chapter."""
    wake()
    if tap_text(S["timer_on"], 1):  # a timer left from an earlier take
        tap_text(S["turn_off"], 1, exact=True)
    for _ in range(2):
        tap(*MENU, 0.8)
        tap_text(S["smaller"], 0.8)
    if S["from_start"]:
        to_chapter_start()
    else:
        for _ in range(4):
            key(89, 0.3)  # rewind to before the "Youth" heading
    time.sleep(1.5)
    with Recording("R09", 40, S["caps"]):
        time.sleep(6)
        tap_text(S["jump"], 5, at="start")
        tap(*MENU, 0.8); tap_text(S["larger"], 1.2)
        tap(*MENU, 0.8); tap_text(S["larger"], 3)
        tap_text(S["sleep"], 1.2, exact=True)
        tap_text(S["end_of_chapter"], 3)


def r10() -> None:
    """Lock screen media controls: pause, play."""
    key(26, 2)
    key(224, 2)
    with Recording("R10", 20, S["caps"]):
        time.sleep(3)
        tap(*LOCK_PLAY, 2.5)
        tap(*LOCK_PLAY, 4)
    swipe(540, 2000, 540, 700, 300, 2)  # unlock


def r11() -> None:
    """Airplane mode on, still playing."""
    wake()
    with Recording("R11", 25, S["caps"]):
        time.sleep(2)
        sh("cmd statusbar expand-settings")  # straight to quick settings, past the emulator's notifications
        time.sleep(2)
        sh("cmd connectivity airplane-mode enable")
        time.sleep(2.5)
        sh("cmd statusbar collapse")
        time.sleep(5)
    sh("cmd connectivity airplane-mode disable")


SCENES = {"R08ph": r08ph, "R09": r09, "R10": r10, "R11": r11}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", choices=list(LANGS), default="en")
    ap.add_argument("--only", help=f"comma-separated scenes: {', '.join(SCENES)} (skips install and pairing)")
    args = ap.parse_args()
    S = LANGS[args.lang]
    if not args.only:
        setup()
        pair()
        download()
    for name in (args.only.split(",") if args.only else list(SCENES)):
        print(f"{name} ...")
        SCENES[name]()
