"""Assemble a cut from its shots file: narration, captures, cards and caption chips -> out/*.mp4 + .srt.

    video\\.venv\\Scripts\\python video\\build.py              # the YouTube cut (shots.json; narration only if missing)
    video\\.venv\\Scripts\\python video\\build.py --cut zh    # the Bilibili cut (shots_zh.json)
    video\\.venv\\Scripts\\python video\\build.py --vo         # regenerate the narration first
    video\\.venv\\Scripts\\python video\\build.py --only S05   # rebuild some shots, then re-join

Steps: narration (docs/make_vo.py with the app's venv, nothing written to its repo) -> cards and overlays rendered with
Playwright -> one MP4 per shot -> joined, loudness-normalised -> SRT and YouTube chapters from the real cut.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

from playwright.async_api import async_playwright

from env import APP_PY, BUILD, OUT, REPO, VIDEO, app_env
from recorder import record

CUTS = {"en": "shots.json", "zh": "shots_zh.json"}
# Per-cut settings, from the shots file (defaults are the YouTube cut's); set in main().
CFG = {"script": "vo_en.txt", "voice": "af_heart", "vo": "vo_en", "name": "epub2ear-youtube-en", "caps": ["caps"],
       "captions": {"e-pub to ear": "epub2ear"}, "todo": {}}
VO = BUILD / "vo_en"
CARDS = VIDEO / "cards"
RENDER = BUILD / "render"  # rendered cards, overlays, shots
W, H, FPS = 1920, 1080, 30
PHONE = (735, 40, 450, 1000)  # where a phone recording goes; matches cards/phoneframe.html


def capture(src: str) -> Path | None:
    """The recording for src, or None if it doesn't exist yet. Recordings listed in the cut's 'todo' count only when
    they are in its first (language-specific) folder; the rest may come from any of its folders."""
    dirs = CFG["caps"][:1] if src in CFG["todo"] else CFG["caps"]
    return next((BUILD / d / f"{src}.mp4" for d in dirs if (BUILD / d / f"{src}.mp4").exists()), None)


def todo_path(src: str) -> Path:
    what = CFG["todo"].get(src, "")
    key = hashlib.sha1(json.dumps([src, what, hashlib.sha1((CARDS / "todo.html").read_bytes()).hexdigest()],
                                  ensure_ascii=False).encode()).hexdigest()[:10]
    return RENDER / f"todo-{src}-{key}.png"


def run(cmd: list[str], **kw) -> None:
    subprocess.run(cmd, check=True, **kw)


# ---------------------------------------------------------------- narration and times
def narration(force: bool) -> None:
    if not force and all((VO / f"S{i:02d}.json").exists() for i in range(1, 12)):
        return
    run([str(APP_PY), str(REPO / "docs" / "make_vo.py"), str(REPO / "docs" / CFG["script"]), "--voice", CFG["voice"],
         "--out", str(VO), "--timings"], env=app_env())


def wav_len(shot: str) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          str(VO / f"{shot}.wav")], capture_output=True, text=True, check=True).stdout
    return float(out)


class Clock:
    """Resolves 'sN+x' against a shot's sentence starts."""

    def __init__(self, shot: dict, lead: float, tail: float):
        self.silent = shot.get("silent")
        self.sentences = [] if self.silent else json.loads((VO / f"{shot['id']}.json").read_text(encoding="utf-8"))
        self.lead = lead
        self.length = shot.get("length") or (wav_len(shot["id"]) + lead + tail)

    def t(self, v) -> float:
        if isinstance(v, (int, float)):
            return float(v)
        m = re.fullmatch(r"s(\d+)([+-][\d.]+)?", v.strip())
        if not m:
            raise ValueError(f"bad time {v!r}")
        return self.lead + self.sentences[int(m.group(1))]["start"] + float(m.group(2) or 0)


# ---------------------------------------------------------------- cards and overlays (Playwright)
def card_path(name: str, params: dict, length: float) -> Path:
    files = hashlib.sha1(b"".join((CARDS / f).read_bytes() for f in (f"{name}.html", "base.css", "params.js")))
    key = hashlib.sha1(json.dumps([name, params, round(length, 2), files.hexdigest()],
                                  sort_keys=True).encode()).hexdigest()[:10]
    return RENDER / f"card-{name}-{key}.mp4"


def overlay_path(ov: dict) -> Path:
    key = hashlib.sha1(json.dumps([ov["chips"], ov.get("pos"), ov.get("big"),
                                   (CARDS / "overlay.html").stat().st_mtime], sort_keys=True,
                                  ensure_ascii=False).encode()).hexdigest()[:10]
    return RENDER / f"ov-{key}.png"


async def render_assets(cards: list[tuple[str, dict, float, Path]], overlays: list[dict], missing: list[str]) -> None:
    todo_cards = [c for c in cards if not c[3].exists()]
    todo_ov = [o for o in overlays if not overlay_path(o).exists()]
    todo_caps = [m for m in missing if not todo_path(m).exists()]
    frame = RENDER / "phoneframe.png"
    if not (todo_cards or todo_ov or todo_caps or not frame.exists()):
        return
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        ctx = await browser.new_context(viewport={"width": 1536, "height": 864}, device_scale_factor=1.25)
        page = await ctx.new_page()
        if not frame.exists():
            await page.goto((CARDS / "phoneframe.html").as_uri())
            await page.screenshot(path=str(frame), omit_background=True)
        for ov in todo_ov:
            q = [("pos", ov.get("pos", "bottom"))] + ([("big", "1")] if ov.get("big") else [])
            q += [("c", c) for c in ov["chips"]]
            await page.goto((CARDS / "overlay.html").as_uri() + "?" + urllib.parse.urlencode(q))
            await page.evaluate("document.fonts.ready")
            await page.wait_for_timeout(150)
            await page.screenshot(path=str(overlay_path(ov)), omit_background=True)
        for src in todo_caps:
            why = "等新版网页界面做好再录" if CFG["vo"] == "vo_zh" else "Waiting for the new web UI"
            await page.goto((CARDS / "todo.html").as_uri() + "?" + urllib.parse.urlencode(
                {"id": f"{src} · 待录", "what": CFG["todo"].get(src, src), "why": why}))
            await page.evaluate("document.fonts.ready")
            await page.wait_for_timeout(200)
            await page.screenshot(path=str(todo_path(src)))
        for name, params, length, out in todo_cards:
            print(f"  card {name} ({length:.1f} s)")
            await page.goto((CARDS / f"{name}.html").as_uri() + "?" + urllib.parse.urlencode(
                {k: f"{v:.3f}" for k, v in params.items()}))
            await page.evaluate("document.fonts.ready")
            await page.wait_for_timeout(400)
            async with record(page, out):
                await page.evaluate("document.body.classList.remove('hold')")
                await page.wait_for_timeout(int(length * 1000) + 300)
        await browser.close()


# ---------------------------------------------------------------- one shot
def seg_filter(i: int, seg: dict, src_start: float, dur: float, frame_in: int | None) -> tuple[str, str]:
    """Filter chain for segment i, reading input [i], giving [v{i}] (W x H, FPS, dur seconds)."""
    speed = seg.get("speed", 1.0)
    fit = (f"setpts=(PTS-STARTPTS)/{speed},fps={FPS},tpad=stop_mode=clone:stop_duration=600,"
           f"trim=duration={dur:.3f},setpts=PTS-STARTPTS")
    head = f"trim=start={src_start:.3f},"
    lay = seg.get("layout", "web")
    if lay == "web":
        return f"[{i}:v]{head}{fit},scale={W}:{H}:flags=lanczos,setsar=1,format=yuv420p[v{i}]", ""
    if lay == "zoom":
        x, y, w, h = seg["crop"]
        return f"[{i}:v]{head}{fit},crop={w}:{h}:{x}:{y},scale={W}:{H}:flags=lanczos,setsar=1,format=yuv420p[v{i}]", ""
    if lay == "phone":
        px, py, pw, ph = PHONE
        return (f"[{i}:v]{head}{fit},scale={pw}:{ph}:flags=lanczos,setsar=1[p{i}];"
                f"color=c=0x0f1216:s={W}x{H}:r={FPS}:d={dur:.3f}[bg{i}];"
                f"[bg{i}][p{i}]overlay={px}:{py}[pf{i}];[pf{i}][{frame_in}:v]overlay=0:0:shortest=1,format=yuv420p[v{i}]"), ""
    if lay == "split":
        a, b = i, i + 100  # the second input index is patched in by the caller
        crop = "crop=960:1080:480:0"
        return (f"[{a}:v]{head}{fit},{crop}[l{i}];[{{B}}:v]{head}{fit},{crop}[r{i}];"
                f"[l{i}][r{i}]hstack,drawbox=x=958:y=0:w=4:h={H}:color=0x0f1216:t=fill,setsar=1,format=yuv420p[v{i}]"), ""
    raise ValueError(lay)


def build_shot(shot: dict, clock: Clock, out: Path) -> None:
    L = clock.length
    segs = shot["segments"]
    inputs: list[str] = []
    graph: list[str] = []
    frame_in = None
    starts = []
    t = 0.0
    for k, seg in enumerate(segs):
        end = clock.t(seg["to"]) if "to" in seg else L
        starts.append((t, end))
        t = end
    if abs(t - L) > 1e-3:
        raise ValueError(f"{shot['id']}: the last segment must run to the end")

    def add_input(args: list[str]) -> int:
        inputs.extend(args)
        return sum(1 for a in inputs if a == "-i") - 1

    labels = []
    for k, seg in enumerate(segs):
        a, b = starts[k]
        dur = b - a
        if dur <= 0.01:
            raise ValueError(f"{shot['id']} segment {k}: empty ({a:.2f}-{b:.2f})")
        src = seg["src"]
        if isinstance(src, str) and src.startswith("card:"):
            name = src[5:]
            params = next((s.get("params") for s in segs if s["src"] == src and s.get("params")), {}) or {}
            path = card_path(name, {p: clock.t(v) for p, v in params.items()}, L)
            idx = add_input(["-i", str(path)])
            graph.append(f"[{idx}:v]trim=start={a:.3f}:duration={dur:.3f},setpts=PTS-STARTPTS,fps={FPS},"
                         f"tpad=stop_mode=clone:stop_duration=60,trim=duration={dur:.3f},"
                         f"scale={W}:{H},setsar=1,format=yuv420p[v{k}]")
        elif missing := next((x for x in ([src] if isinstance(src, str) else src) if not capture(x)), None):
            idx = add_input(["-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", str(todo_path(missing))])
            graph.append(f"[{idx}:v]scale={W}:{H}:flags=lanczos,setsar=1,format=yuv420p[v{k}]")
        elif isinstance(src, list):
            ia = add_input(["-i", str(capture(src[0]))])
            ib = add_input(["-i", str(capture(src[1]))])
            f, _ = seg_filter(ia, seg, seg.get("from", 0), dur, None)
            graph.append(f.replace("{B}", str(ib)).replace(f"[v{ia}]", f"[v{k}]"))
        else:
            if seg.get("layout") == "phone":  # a filter input is used once, so each phone segment gets its own frame
                frame_in = add_input(["-loop", "1", "-framerate", str(FPS), "-i", str(RENDER / "phoneframe.png")])
            idx = add_input(["-i", str(capture(src))])
            f, _ = seg_filter(idx, seg, seg.get("from", 0), dur, frame_in)
            graph.append(f.replace(f"[v{idx}]", f"[v{k}]"))
        labels.append(f"[v{k}]")
    graph.append(f"{''.join(labels)}concat=n={len(labels)}:v=1:a=0[base]")

    last = "base"
    for j, ov in enumerate(shot.get("overlays", [])):
        a = clock.t(ov.get("at", 0))
        b = clock.t(ov["to"]) if "to" in ov else L
        idx = add_input(["-loop", "1", "-framerate", str(FPS), "-t", f"{L:.3f}", "-i", str(overlay_path(ov))])
        graph.append(f"[{idx}:v]format=rgba,fade=in:st={a:.3f}:d=0.25:alpha=1,"
                     f"fade=out:st={max(a, b - 0.25):.3f}:d=0.25:alpha=1[o{j}]")
        graph.append(f"[{last}][o{j}]overlay=0:0:enable='between(t,{a:.3f},{b:.3f})'[m{j}]")
        last = f"m{j}"

    if shot.get("silent"):
        aidx = add_input(["-f", "lavfi", "-t", f"{L:.3f}", "-i", "anullsrc=r=24000:cl=mono"])
        graph.append(f"[{aidx}:a]aformat=sample_rates=48000:channel_layouts=stereo[aout]")
    else:
        aidx = add_input(["-i", str(VO / f"{shot['id']}.wav")])
        ms = int(clock.lead * 1000)
        graph.append(f"[{aidx}:a]adelay={ms}|{ms},apad,atrim=duration={L:.3f},"
                     f"aformat=sample_rates=48000:channel_layouts=stereo[aout]")
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(graph),
         "-map", f"[{last}]", "-map", "[aout]", "-t", f"{L:.3f}", "-r", str(FPS),
         "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
         "-c:a", "pcm_s16le", str(out)])
    print(f"  {shot['id']}: {L:.2f} s")


# ---------------------------------------------------------------- the whole cut
def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def cues(text: str, a: float, b: float) -> list[tuple[str, float, float]]:
    """One caption per sentence; long Chinese sentences are split at commas, timed by their share of characters."""
    if not re.search(r"[\u4e00-\u9fff]", text) or len(text) <= 22:
        return [(text, a, b)]
    parts, cur = [], ""
    for piece in re.split(r"(?<=[，；：])", text):
        quoted = cur.count("“") > cur.count("”")  # never break inside a quotation
        if cur and len(cur) + len(piece) > 22 and not quoted:
            parts.append(cur)
            cur = ""
        cur += piece
    parts.append(cur)
    out, t, n = [], a, sum(len(p) for p in parts)
    for p in parts:
        d = (b - a) * len(p) / n
        out.append((p.rstrip("，；："), t, t + d))
        t += d
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    global VO
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cut", choices=list(CUTS), default="en", help="en: YouTube (shots.json), zh: Bilibili (shots_zh.json)")
    ap.add_argument("--vo", action="store_true", help="regenerate the narration")
    ap.add_argument("--only", help="comma-separated shots to rebuild (others are reused)")
    ap.add_argument("--no-music", action="store_true", help="narration only, no background music")
    args = ap.parse_args()

    spec = json.loads((VIDEO / CUTS[args.cut]).read_text(encoding="utf-8"))
    CFG.update({k: spec[k] for k in CFG if k in spec})
    VO = BUILD / CFG["vo"]
    NAME = CFG["name"]
    RENDER.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    narration(args.vo)

    shots = spec["shots"]
    clocks = {s["id"]: Clock(s, spec["lead"], spec["tail"]) for s in shots}
    cards, overlays = [], []
    for s in shots:
        c = clocks[s["id"]]
        # one render per card per shot, with the params of its first segment that has any (as build_shot does)
        for src in dict.fromkeys(seg["src"] for seg in s["segments"]
                                 if isinstance(seg["src"], str) and seg["src"].startswith("card:")):
            raw = next((x.get("params") for x in s["segments"] if x["src"] == src and x.get("params")), {}) or {}
            params = {p: c.t(v) for p, v in raw.items()}
            cards.append((src[5:], params, c.length, card_path(src[5:], params, c.length)))
        overlays += s.get("overlays", [])
    srcs = [x for s in shots for seg in s["segments"] for x in ([seg["src"]] if isinstance(seg["src"], str) else seg["src"])
            if not x.startswith("card:")]
    missing = sorted({x for x in srcs if not capture(x)})
    unknown = [x for x in missing if x not in CFG["todo"]]
    if unknown:
        raise SystemExit(f"missing recordings: {', '.join(unknown)}")
    if missing:  # a cut with placeholder slates is a draft: say so in its file names, so it isn't uploaded by mistake
        print(f"placeholders for: {', '.join(missing)}")
        NAME += "-draft"
    asyncio.run(render_assets(cards, overlays, missing))

    only = set(args.only.split(",")) if args.only else None
    parts = []
    for s in shots:
        out = RENDER / f"shot-{args.cut}-{s['id']}.mkv"
        if not out.exists() or only is None or s["id"] in only:
            build_shot(s, clocks[s["id"]], out)
        parts.append(out)

    # join (all shots share codec settings), then normalise loudness for YouTube (-14 LUFS)
    lst = RENDER / f"shots-{args.cut}.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    final = OUT / f"{NAME}.mp4"
    if args.no_music:
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
             "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k",
             "-movflags", "+faststart", str(final)])
    else:
        # background music (make_music.py), fitted to this cut: its sections follow the shots, it ducks under every
        # sentence. The narration is normalised on its own first, so loudnorm never lifts the music in the gaps.
        import make_music
        energy, spans, end_screen, t = [], [], None, 0.0
        for i, s in enumerate(shots):
            c = clocks[s["id"]]
            energy.append((t, make_music.default_energy(i, len(shots), bool(s.get("silent")))))
            if s.get("silent") and end_screen is None:
                end_screen = t
            spans += [(t + c.lead + x["start"], t + c.lead + x["end"]) for x in c.sentences]
            t += c.length
        music = RENDER / f"music-{args.cut}.wav"
        make_music.render(music, t, energy, spans, end_screen, level_db=-25)
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(music),
             "-filter_complex", "[0:a]loudnorm=I=-14:TP=-2:LRA=11,aresample=48000[v];"
             "[v][1:a]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.84:level=false[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-ar", "48000", "-c:a", "aac", "-b:a", "192k",
             "-movflags", "+faststart", str(final)])

    # captions and chapters from the real shot starts
    srt, chapters, t0, n = [], [], 0.0, 1
    for s in shots:
        c = clocks[s["id"]]
        chapters.append((t0, s["title"], s.get("silent")))
        for x in c.sentences:
            text = x["text"]
            for said, shown in CFG["captions"].items():
                text = text.replace(said, shown)
            for line, a, b in cues(text, t0 + c.lead + x["start"], t0 + c.lead + x["end"]):
                srt.append(f"{n}\n{srt_time(a)} --> {srt_time(b)}\n{line}\n")
                n += 1
        t0 += c.length
    (OUT / f"{NAME}.srt").write_text("\n".join(srt), encoding="utf-8")
    chap = "\n".join(f"{int(t // 60)}:{int(t % 60):02d} {title}" for t, title, silent in chapters if not silent)
    (OUT / f"{NAME}.chapters.txt").write_text(chap + "\n", encoding="utf-8")
    print(f"\n{final}  ({t0:.1f} s)\n\nChapters:\n{chap}")


if __name__ == "__main__":
    main()
