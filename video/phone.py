"""adb helpers for the phone captures (the `promo` emulator, or any device adb sees)."""
from __future__ import annotations

import subprocess
import threading
import time
from pathlib import Path

from env import ADB, CAPS


def adb(*args: str, check: bool = True) -> str:
    r = subprocess.run([str(ADB), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        raise RuntimeError(f"adb {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def sh(cmd: str) -> str:
    return adb("shell", cmd)


def tap(x: int, y: int, pause: float = 0.6) -> None:
    sh(f"input tap {x} {y}")
    time.sleep(pause)


def swipe(x1: int, y1: int, x2: int, y2: int, ms: int = 400, pause: float = 0.6) -> None:
    sh(f"input swipe {x1} {y1} {x2} {y2} {ms}")
    time.sleep(pause)


def key(code: int | str, pause: float = 0.6) -> None:
    sh(f"input keyevent {code}")
    time.sleep(pause)


def find(text: str, exact: bool = False) -> tuple[int, int, int, int] | None:
    """Bounds (x1, y1, x2, y2) of the first on-screen node whose text or description contains (or is) `text`."""
    import html
    import re
    sh("uiautomator dump /sdcard/ui.xml")
    xml = sh("cat /sdcard/ui.xml")
    for m in re.finditer(r'<node [^>]*?(?:text|content-desc)="([^"]*)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', xml):
        t = html.unescape(m.group(1))
        if (t == text) if exact else (text in t):
            return tuple(int(v) for v in m.groups()[1:])
    return None


def tap_text(text: str, pause: float = 0.6, at: str = "center", exact: bool = False) -> bool:
    b = find(text, exact)
    if not b:
        return False
    x1, y1, x2, y2 = b
    x, y = ((x1 + x2) // 2, (y1 + y2) // 2) if at == "center" else (x1 + 60, y1 + 30)
    tap(x, y, pause)
    return True


def screencap(out: Path) -> Path:
    out.write_bytes(subprocess.run([str(ADB), "exec-out", "screencap", "-p"], capture_output=True, check=True).stdout)
    return out


class Recording:
    """`with Recording("R09", 30): ...` runs screenrecord while the block drives the phone, then pulls the file."""

    def __init__(self, name: str, limit: int = 60, dest: Path = CAPS):
        self.name, self.limit, self.dest = name, limit, dest
        self.remote = f"/sdcard/{name}.mp4"

    def __enter__(self):
        sh(f"rm -f {self.remote}")
        self.proc = subprocess.Popen([str(ADB), "shell", "screenrecord", "--bit-rate", "16000000",
                                      "--time-limit", str(self.limit), self.remote])
        time.sleep(1.2)  # screenrecord needs a moment before the first frame
        return self

    def __exit__(self, *exc):
        time.sleep(0.8)
        adb("shell", "pkill -INT screenrecord", check=False)
        self.proc.wait(timeout=30)
        time.sleep(1.5)  # let it finish writing the file
        self.dest.mkdir(parents=True, exist_ok=True)
        out = self.dest / f"{self.name}.mp4"
        adb("pull", self.remote, str(out))
        print(f"  {out.name}")
        return False


def background(fn, *args):
    t = threading.Thread(target=fn, args=args, daemon=True)
    t.start()
    return t
