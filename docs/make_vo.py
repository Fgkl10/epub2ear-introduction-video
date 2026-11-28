"""Make the promo video's voiceover with the project's own Kokoro backend: one WAV per shot.

Run it with the project's virtual environment (the one `pip install -e .` was run in), for example:

    .venv\\Scripts\\python make_vo.py vo_zh.txt --voice zf_xiaoxiao --out vo_zh
    .venv\\Scripts\\python make_vo.py vo_en.txt --voice af_heart --out vo_en

Each line of the text file is `S01<Tab>narration`. Lines starting with # are skipped.
The output folder gets S01.wav, S02.wav, ... and durations.txt with each shot's length.
`--only S03,S07` regenerates just those shots. Your own recordings can replace any WAV with the same name.
"""
from __future__ import annotations

import argparse
import json
import re
import wave
from pathlib import Path

import numpy as np

from desktop.tts.kokoro import KokoroBackend

# Split a shot into sentences, as the converter does, so long shots don't run into Kokoro's length limit.
SENTENCE_END = re.compile(r"(?<=[。！？!?])|(?<=[.:;])\s+")


def read_shots(path: Path) -> list[tuple[str, str]]:
    shots = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        shot, text = line.split("\t", 1)
        shots.append((shot.strip(), text.strip()))
    return shots


def write_wav(path: Path, audio: np.ndarray, rate: int) -> None:
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script", type=Path, help="vo_zh.txt or vo_en.txt")
    ap.add_argument("--voice", required=True, help="e.g. zf_xiaoxiao, zm_yunxi, af_heart, am_michael")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--pause", type=float, default=0.3, help="seconds of silence between sentences")
    ap.add_argument("--out", type=Path, default=Path("vo"))
    ap.add_argument("--only", help="comma-separated shot ids to regenerate, e.g. S03,S07")
    ap.add_argument("--timings", action="store_true",
                    help="also write S01.json, ... with each sentence's start and end in seconds (for captions)")
    args = ap.parse_args()

    only = set(args.only.split(",")) if args.only else None
    tts = KokoroBackend()
    rate = tts.sample_rate
    gap = np.zeros(int(rate * args.pause), dtype=np.float32)
    args.out.mkdir(parents=True, exist_ok=True)

    lengths = {}
    for shot, text in read_shots(args.script):
        if only and shot not in only:
            continue
        parts, timings, pos = [], [], 0
        for sentence in filter(None, (s.strip() for s in SENTENCE_END.split(text))):
            clip = tts.synth(sentence, args.voice, args.speed)
            timings.append({"text": sentence, "start": pos / rate, "end": (pos + len(clip)) / rate})
            pos += len(clip) + len(gap)
            parts += [clip, gap]
        audio = np.concatenate(parts[:-1]) if parts else np.zeros(0, dtype=np.float32)
        write_wav(args.out / f"{shot}.wav", audio, rate)
        if args.timings:
            (args.out / f"{shot}.json").write_text(json.dumps(timings, ensure_ascii=False, indent=1), encoding="utf-8")
        lengths[shot] = len(audio) / rate
        print(f"{shot}: {lengths[shot]:.1f} s")

    # Merge with earlier runs so --only updates its shots instead of appending duplicates.
    durations_file = args.out / "durations.txt"
    durations = {}
    if durations_file.exists():
        for line in durations_file.read_text(encoding="utf-8").splitlines():
            shot, _, seconds = line.partition("\t")
            if seconds:
                durations[shot] = float(seconds)
    durations.update(lengths)
    durations_file.write_text(
        "".join(f"{shot}\t{seconds:.1f}\n" for shot, seconds in sorted(durations.items())),
        encoding="utf-8",
    )
    print(f"total {sum(durations.values()):.1f} s ({len(durations)} shots) -> {args.out}")


if __name__ == "__main__":
    main()
