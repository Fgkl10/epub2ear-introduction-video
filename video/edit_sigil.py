"""The Sigil step of S06: make one edit to the cleaned book and record Sigil showing it before and after.
English (The Prince): remove the "Imprint" chapter. Chinese (《呐喊》, --lang zh): fix a typo in the preface's first
paragraph, 「牵著己逝」 -> 「牵着已逝」 (the Gutenberg text has 己 for 已), which is on the page Sigil opens.

The edit itself is scripted (driving Sigil's GUI by keystrokes is unreliable); Sigil opens the real files, so what
is shown is the book as it was downloaded and as it is uploaded. Sigil opens behind other windows; only its own
window is captured (PrintWindow), never the screen.

    video\\.venv\\Scripts\\python video\\edit_sigil.py [--lang zh]
Then:  video\\.venv\\Scripts\\python video\\capture_web.py [--lang zh] --only R05b
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import re
import subprocess
import time
import zipfile

from PIL import Image

from env import BUILD, CAPS, CAPS_ZH

SIGIL = r"C:\Program Files\Sigil\Sigil.exe"
SRC = BUILD / "edit" / "the-prince.std.epub"
DST = BUILD / "edit" / "the-prince.edited.std.epub"
DROP = "text/ch000.xhtml"  # the Standard Ebooks imprint, which nobody wants read aloud


def fix_typo_zh(src, dst) -> None:
    old, new = "牵著己逝", "牵着已逝"
    hits = 0
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w") as zout:
        for info in zin.infolist():
            data = zin.read(info)
            if info.filename.endswith("ch000.xhtml"):
                text = data.decode("utf-8")
                hits = text.count(old)
                data = text.replace(old, new).encode("utf-8")
            zout.writestr(info, data, zipfile.ZIP_STORED if info.filename == "mimetype" else zipfile.ZIP_DEFLATED)
    if hits != 1:
        raise SystemExit(f"expected the typo once in the preface, found it {hits} times")
    print(f"  wrote {dst.name}")


def remove_imprint() -> None:
    with zipfile.ZipFile(SRC) as zin, zipfile.ZipFile(DST, "w") as zout:
        for info in zin.infolist():
            if info.filename.endswith(DROP):
                continue
            data = zin.read(info)
            if info.filename.endswith("content.opf"):
                text = data.decode("utf-8")
                item = re.search(rf'<item href="{re.escape(DROP)}" id="([^"]+)"[^>]*/>\s*', text)
                text = text.replace(item.group(0), "")
                text = re.sub(rf'<itemref idref="{item.group(1)}"\s*/>\s*', "", text)
                data = text.encode("utf-8")
            elif info.filename.endswith("nav.xhtml"):
                data = re.sub(rf'<li>\s*<a href="{re.escape(DROP)}">.*?</a>\s*</li>\s*'.encode(), b"",
                              data, flags=re.S)
            elif info.filename.endswith("toc.ncx"):
                data = re.sub(rf'<navPoint id="[^"]+">(?:(?!</navPoint>).)*?{re.escape(DROP)}.*?</navPoint>\s*'.encode(),
                              b"", data, flags=re.S)
            assert DROP.encode() not in data or info.filename.endswith(".xhtml"), info.filename
            # the mimetype entry must stay first and uncompressed
            zout.writestr(info, data, zipfile.ZIP_STORED if info.filename == "mimetype" else zipfile.ZIP_DEFLATED)
    print(f"  wrote {DST.name}")


# Only Sigil's own window is captured, with PrintWindow: a screen grab would record whatever covers it.
user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
user32.SetProcessDPIAware()
PW_RENDERFULLCONTENT = 2


def sigil_hwnd(pid: int) -> int:
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def each(hwnd, _):
        p = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        n = user32.GetWindowTextLengthW(hwnd)
        if p.value == pid and user32.IsWindowVisible(hwnd) and n:
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            if ".epub" in buf.value.lower():
                found.append(hwnd)
        return True

    for _ in range(60):
        found.clear()
        user32.EnumWindows(each, 0)
        if found:
            return found[0]
        time.sleep(1)
    raise SystemExit("Sigil's window never showed the book; check for a first-run dialog and close it.")


def grab(hwnd: int) -> Image.Image:
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc = user32.GetWindowDC(hwnd)
    mem = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mem, bmp)
    user32.PrintWindow(hwnd, mem, PW_RENDERFULLCONTENT)
    head = (ctypes.c_uint32 * 10)(40, w, -h, 1 | (32 << 16), 0, 0, 0, 0, 0, 0)  # BITMAPINFOHEADER, top-down
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mem, bmp, 0, h, buf, head, 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mem)
    user32.ReleaseDC(hwnd, hdc)
    return Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1)


def record_sigil(book, out, seconds: float = 6) -> None:
    subprocess.run(["taskkill", "/IM", "Sigil.exe", "/F"], capture_output=True)
    proc = subprocess.Popen([SIGIL, str(book)])
    hwnd = sigil_hwnd(proc.pid)
    user32.MoveWindow(hwnd, 0, 0, 1920, 1080, True)  # a fixed size, without stealing focus
    time.sleep(4)  # let it finish loading and drawing
    still = out.with_suffix(".png")
    grab(hwnd).save(still)
    proc.kill()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "30", "-t", str(seconds),
                    "-i", str(still), "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,"
                    "pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0xf3f2ee,format=yuv420p",
                    "-c:v", "libx264", "-crf", "16", str(out)], check=True)
    print(f"  {out.name}: Sigil still, {seconds:.0f} s (check {still.name} before using it)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", choices=["en", "zh"], default="en")
    args = ap.parse_args()
    if args.lang == "zh":
        src, dst, caps = BUILD / "edit" / "nahan.std.epub", BUILD / "edit" / "nahan.edited.std.epub", CAPS_ZH
    else:
        src, dst, caps = SRC, DST, CAPS
    if not src.exists():
        raise SystemExit(f"{src} is missing: run capture_web.py --only R05a first.")
    if args.lang == "zh":
        fix_typo_zh(src, dst)
    else:
        remove_imprint()
    record_sigil(src, caps / "R05s1.mp4")
    record_sigil(dst, caps / "R05s2.mp4")
