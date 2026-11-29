"""Render a short cut (no voice): short.html stepped frame by frame -> H.264, sound.py -> music + effects -> MP4.

    video\\.venv\\Scripts\\python video\\short\\render.py --cut en          # out/epub2ear-youtube-short-en.mp4
    video\\.venv\\Scripts\\python video\\short\\render.py --cut zh          # out/epub2ear-bilibili-short-zh.mp4
    video\\.venv\\Scripts\\python video\\short\\render.py --cut en --preview  # half size, 30 fps, build/short/
    video\\.venv\\Scripts\\python video\\short\\render.py --cut en --sheet    # contact sheet of every scene

Frames are not recorded in real time: for frame i the page is set to t = i / fps (every animation is paused and
seeked), then screenshotted, so fast cuts never stutter or drift off the beat.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import subprocess
import sys
from pathlib import Path

from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from env import BUILD, OUT  # noqa: E402

import sound  # noqa: E402

WORK = BUILD / "short"
STILLS = WORK / "stills"


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, **kw)


def make_stills(cut: dict) -> None:
    """Frames and crops from the existing recordings; nothing is recorded anew."""
    STILLS.mkdir(parents=True, exist_ok=True)
    for key, (folder, src, at, *crop) in cut["stills"].items():
        out = STILLS / f"{cut['lang']}-{key}.png"
        if out.exists():
            continue
        vf = ["-vf", "crop={2}:{3}:{0}:{1}".format(*crop[0])] if crop else []
        run(["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-i", str(BUILD / folder / src), "-frames:v", "1", *vf, str(out)])
        print(f"  still {out.name}")


async def open_page(p, cut: dict, scale: float):
    browser = await p.chromium.launch()
    ctx = await browser.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=scale)
    page = await ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    await page.add_init_script(f"window.CUT = {json.dumps(cut, ensure_ascii=False)};"
                               f"window.STILLS = {json.dumps(STILLS.as_uri() + '/')};")
    await page.goto((HERE / "short.html").as_uri(), timeout=120000)
    await page.evaluate("document.fonts.ready")
    weights = ["900 100px Inter", "800 100px Inter", "700 100px Inter", "600 100px Inter", "700 50px 'JetBrains Mono'",
               "900 100px 'Noto Sans SC'", "700 100px 'Noto Sans SC'", "600 30px 'Noto Sans SC'",
               "400 30px 'Source Serif 4'", "400 30px 'Noto Serif SC'"]
    await page.wait_for_function("ws => Promise.all(ws.map(w => document.fonts.load(w, 'Aa中文'))).then(() => true)",
                                 arg=weights, timeout=120000)
    await page.evaluate("Promise.all([...document.images].map(i => i.decode().catch(() => null)))")
    if errors:
        raise SystemExit("page error: " + "; ".join(errors))
    tl = await page.evaluate("window.TIMELINE")
    return browser, page, tl


def report(tl: dict) -> None:
    beat = 60 / tl["bpm"]
    print(f"{tl['duration']:.2f} s, {tl['duration'] / beat:.1f} beats at {tl['bpm']} BPM")
    for s in tl["scenes"]:
        print(f"  {s['type']:<10} {s['start']:6.2f} s = beat {s['start'] / beat:5.1f}   ({s['beats']} beats)")
    for w in tl["warnings"]:
        print("  readability:", w)


async def sheet(cut: dict, out: Path) -> None:
    """One frame late in each scene (after its entrances) plus one early, tiled."""
    async with async_playwright() as p:
        browser, page, tl = await open_page(p, cut, 0.5)
        report(tl)
        beat = 60 / tl["bpm"]
        times = []
        for s in tl["scenes"]:
            times += [s["start"] + min(1.5 * beat, (s["end"] - s["start"]) / 3), s["end"] - 0.6 * beat]
        shots = []
        for i, t in enumerate(times):
            await page.evaluate("t => seek(t)", t)
            f = WORK / f"sheet-{cut['lang']}-{i:02d}.png"
            await page.screenshot(path=str(f))
            shots.append(f)
        await browser.close()
    cols = 4
    args = [a for f in shots for a in ("-i", str(f))]
    rows = -(-len(shots) // cols)
    layout = "|".join(f"{(i % cols) * 960}_{(i // cols) * 540}" for i in range(len(shots)))
    run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex",
         f"xstack=inputs={len(shots)}:layout={layout}:fill=black,scale={cols * 480}:{rows * 270}", str(out)])
    print(out)


async def frames(cut: dict, fps: int, scale: float, video: Path) -> dict:
    async with async_playwright() as p:
        browser, page, tl = await open_page(p, cut, scale)
        report(tl)
        n = int(round(tl["duration"] * fps))
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg",
                                "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
                                "-r", str(fps), str(video)], stdin=subprocess.PIPE)
        for i in range(n):
            await page.evaluate("t => seek(t)", i / fps)
            enc.stdin.write(await page.screenshot(type="jpeg", quality=94))
            if i % (fps * 5) == 0:
                print(f"  frame {i}/{n}", flush=True)
        enc.stdin.close()
        if enc.wait():
            raise SystemExit("ffmpeg failed")
        await browser.close()
    return tl


def master(raw: Path, video: Path, final: Path) -> None:
    """Two-pass loudnorm of the music + effects mix to -14 LUFS, then a 16 kHz low-pass (the clicks and hats above it
    made the AAC encoder overshoot by ~4 dB) and a 4x-oversampled limiter, so the AAC stays under -1 dBTP. Muxed with
    the picture."""
    probe = run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af", "loudnorm=I=-14:TP=-2:LRA=11:print_format=json",
                 "-f", "null", "-"], capture_output=True, text=True).stderr
    m = json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", probe).group(0))
    af = (f"loudnorm=I=-14:TP=-2:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,"
          "lowpass=f=16000:p=2,aresample=192000,alimiter=limit=0.75:attack=1:release=60:level=false,aresample=48000")
    run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-i", str(raw), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
         "-af", af, "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(final)])


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cut", choices=["en", "zh"], default="en")
    ap.add_argument("--preview", action="store_true", help="half size, 30 fps, written to build/short/")
    ap.add_argument("--sheet", action="store_true", help="contact sheet only (build/short/sheet-<cut>.png)")
    ap.add_argument("--audio-only", action="store_true", help="re-make the sound on the last rendered picture")
    args = ap.parse_args()

    cut = json.loads((HERE / f"short_{args.cut}.json").read_text(encoding="utf-8"))
    WORK.mkdir(parents=True, exist_ok=True)
    make_stills(cut)
    if args.sheet:
        asyncio.run(sheet(cut, WORK / f"sheet-{args.cut}.png"))
        return

    tag = "preview-" if args.preview else ""
    video = WORK / f"{tag}picture-{args.cut}.mp4"
    tlf = WORK / f"{tag}timeline-{args.cut}.json"
    if args.audio_only:
        tl = json.loads(tlf.read_text(encoding="utf-8"))
    else:
        tl = asyncio.run(frames(cut, 30 if args.preview else cut["fps"], 0.5 if args.preview else 1.0, video))
        tlf.write_text(json.dumps(tl, ensure_ascii=False, indent=1), encoding="utf-8")
    raw = WORK / f"{tag}sound-{args.cut}.wav"
    sound.render(raw, tl)
    OUT.mkdir(parents=True, exist_ok=True)
    final = (WORK / f"preview-{cut['name']}.mp4") if args.preview else (OUT / f"{cut['name']}.mp4")
    master(raw, video, final)
    print(f"\n{final}  ({tl['duration']:.1f} s)")


if __name__ == "__main__":
    main()
