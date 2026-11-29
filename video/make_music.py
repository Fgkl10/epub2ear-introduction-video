"""Original background music for the promo cuts, synthesized here from sine waves and noise: no samples, no loops,
no outside material, so there is nothing to license.

D major, 90 BPM, an 8-bar progression (D - Bm - G - A - D/F# - G - Em - A7). Layers: a warm pad, a soft plucked
arpeggio with a ping-pong echo, a sine bass, a very light kick and shaker, and (on the end screen only) a bell melody.
The arrangement follows the cut: sparse under the story (S01-S03), bass and drums from the "what it is" shot (S04), a
little lift for the call to action, full on the end screen, then a fade. Wherever the narration speaks, the music is
ducked by about 10 dB.

build.py calls render() with the cut's timeline. On its own it renders a 60 s preview:

    video\\.venv\\Scripts\\python video\\make_music.py preview.wav
"""
from __future__ import annotations

import argparse
import wave
from pathlib import Path

import numpy as np

SR = 48000
BPM = 90
BEAT = 60 / BPM
BAR = 4 * BEAT

# One chord per bar: (bass note, pad voices), MIDI numbers.
CHORDS = [
    (38, [57, 61, 64, 66, 69]),  # Dmaj7(9)
    (35, [54, 57, 62, 66, 69]),  # Bm7
    (31, [55, 59, 62, 66, 71]),  # Gmaj7
    (33, [57, 61, 64, 69, 71]),  # A(add9)
    (30, [57, 62, 66, 69, 74]),  # D/F#
    (31, [55, 59, 62, 67, 71]),  # G
    (28, [55, 59, 62, 64, 67]),  # Em7
    (33, [57, 61, 64, 67, 69]),  # A7
]
ARP = [0, 2, 4, 2, 1, 3, 4, 3]  # which of the upper pad voices each eighth note plays
# End-screen melody, one list per bar: (beat, length in beats, MIDI note)
MELODY = [
    [(0, 1.5, 78), (1.5, 0.5, 76), (2, 2, 74)],
    [(0, 1, 78), (1, 1, 81), (2, 2, 78)],
    [(0, 1.5, 79), (1.5, 0.5, 78), (2, 1, 76), (3, 1, 74)],
    [(0, 3, 76), (3, 1, 73)],
    [(0, 1.5, 74), (1.5, 0.5, 76), (2, 2, 78)],
    [(0, 1, 83), (1, 1, 81), (2, 2, 79)],
    [(0, 1.5, 78), (1.5, 0.5, 76), (2, 2, 74)],
    [(0, 2, 76), (2, 2, 69)],
]


def hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def ramp(x, lo, hi):
    return np.clip((np.asarray(x, dtype=float) - lo) / (hi - lo), 0, 1)


class Track:
    def __init__(self, seconds: float, seed: int = 7):
        self.n = int((seconds + 4) * SR)
        self.L = np.zeros(self.n)
        self.R = np.zeros(self.n)
        self.rng = np.random.default_rng(seed)

    def add(self, t: float, sig: np.ndarray, gain_l: float, gain_r: float, buf: str = "") -> None:
        i = int(t * SR)
        if i >= self.n or i + len(sig) <= 0:
            return
        if i < 0:
            sig, i = sig[-i:], 0
        sig = sig[: self.n - i]
        self.L[i:i + len(sig)] += sig * gain_l
        self.R[i:i + len(sig)] += sig * gain_r


def tone(freq: float, seconds: float, harmonics: list[float], decay: float | None, detune: float = 0.0,
         phase: float = 0.0, harm_decay: bool = True) -> np.ndarray:
    t = np.arange(int(seconds * SR)) / SR
    f = freq * 2 ** (detune / 1200)
    out = np.zeros_like(t)
    for h, a in enumerate(harmonics, start=1):
        if a == 0 or f * h > 16000:
            continue
        env = np.exp(-t * h / decay) if (decay and harm_decay) else (np.exp(-t / decay) if decay else 1.0)
        out += a * env * np.sin(2 * np.pi * f * h * t + phase * h)
    return out


def attack_release(n: int, attack: float, release_at: float, release: float) -> np.ndarray:
    t = np.arange(n) / SR
    env = 1 - np.exp(-t / max(attack, 1e-4))
    rel = np.clip((t - release_at) / release, 0, 1)
    return env * np.cos(rel * np.pi / 2) ** 2


def convolve(x: np.ndarray, ir: np.ndarray, block: int = 1 << 17) -> np.ndarray:
    """FFT overlap-add, so a 4-minute track doesn't need one giant transform."""
    m = len(ir)
    size = 1 << int(np.ceil(np.log2(block + m - 1)))
    H = np.fft.rfft(ir, size)
    out = np.zeros(len(x) + m - 1)
    for s in range(0, len(x), block):
        seg = x[s:s + block]
        y = np.fft.irfft(np.fft.rfft(seg, size) * H, size)[: len(seg) + m - 1]
        out[s:s + len(y)] += y
    return out[: len(x)]


def smooth_steps(points: list[tuple[float, float]], seconds: float, ramp_s: float = 2.0) -> np.ndarray:
    """Energy per sample: steps at the given times, eased over ramp_s."""
    rate = 100
    k = np.zeros(int(seconds * rate) + 1)
    pts = sorted(points)
    for i, (t, v) in enumerate(pts):
        end = pts[i + 1][0] if i + 1 < len(pts) else seconds
        k[int(t * rate):int(end * rate) + 1] = v
    w = int(ramp_s * rate)
    k = np.convolve(np.pad(k, (w, w), mode="edge"), np.ones(w) / w, mode="same")[w:-w]
    return np.interp(np.arange(int(seconds * SR)) / SR, np.arange(len(k)) / rate, k)


def duck_gain(spans: list[tuple[float, float]], seconds: float, depth_db: float = -10.0) -> np.ndarray:
    """1 where nobody speaks, depth_db where the narration does; gaps under 1.2 s stay ducked (no pumping)."""
    rate = 100
    mask = np.zeros(int(seconds * rate) + 1)
    for a, b in spans:
        mask[max(0, int((a - 0.12) * rate)):int((b + 0.1) * rate) + 1] = 1
    i, n = 0, len(mask)
    while i < n:  # close short gaps
        if mask[i] == 0:
            j = i
            while j < n and mask[j] == 0:
                j += 1
            if 0 < i and j < n and (j - i) / rate < 1.2:
                mask[i:j] = 1
            i = j
        else:
            i += 1
    out = np.zeros(n)
    g = 0.0
    for k in range(n):  # fast down (0.15 s), slow up (0.8 s)
        g += (mask[k] - g) * (1 - np.exp(-1 / (rate * (0.15 if mask[k] > g else 0.8))))
        out[k] = g
    depth = 10 ** (depth_db / 20)
    gain = 1 - (1 - depth) * out
    return np.interp(np.arange(int(seconds * SR)) / SR, np.arange(n) / rate, gain)


def compose(seconds: float, energy: list[tuple[float, float]], spans: list[tuple[float, float]],
            end_screen: float | None) -> np.ndarray:
    tr = Track(seconds)
    e = smooth_steps(energy, seconds + 4)
    E = lambda t: float(e[min(int(t * SR), len(e) - 1)])
    send_l, send_r = np.zeros(tr.n), np.zeros(tr.n)  # reverb send
    bars = int(np.ceil(seconds / BAR)) + 1

    for b in range(bars):
        t0 = b * BAR
        bass, voices = CHORDS[b % len(CHORDS)]
        lvl = E(t0)
        # pad: two detuned copies, one per side; soft attack, long crossfade into the next bar
        n = int((BAR + 1.4) * SR)
        env = attack_release(n, 0.5, BAR, 1.4)
        for v in voices:
            ph = tr.rng.uniform(0, 2 * np.pi)
            harm = [1, 0.32, 0.14, 0.06, 0.025]
            sl = tone(hz(v), n / SR, harm, None, -6, ph) * env
            sr_ = tone(hz(v), n / SR, harm, None, +6, ph + 1.1) * env
            g = 0.030 * (0.75 + 0.35 * lvl)
            i = int(t0 * SR)
            m = min(n, tr.n - i)
            if m <= 0:
                continue
            tr.L[i:i + m] += sl[:m] * g
            tr.R[i:i + m] += sr_[:m] * g
            send_l[i:i + m] += sl[:m] * g * 0.5
            send_r[i:i + m] += sr_[:m] * g * 0.5
        # arpeggio: eighth notes on the upper chord tones, an octave up
        upper = sorted(voices)
        for k, idx in enumerate(ARP):
            t = t0 + k * BEAT / 2 + tr.rng.normal(0, 0.004)
            a = float(ramp(E(t), 0.3, 0.65)) * (0.9 + 0.2 * tr.rng.random()) * (1.1 if k % 2 == 0 else 0.85)
            if a <= 0.01:
                continue
            sig = tone(hz(upper[idx] + 12), 1.4, [1, 0.35, 0.12, 0.05], 0.32)
            sig[: int(0.003 * SR)] *= np.linspace(0, 1, int(0.003 * SR))
            pan = 0.3 if k % 2 else -0.3
            gl, gr = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
            g = 0.050 * a
            tr.add(t, sig, g * gl, g * gr)
            # ping-pong echo: dotted eighth to the other side, then back
            tr.add(t + 0.75 * BEAT, sig, g * gr * 0.35, g * gl * 0.35)
            tr.add(t + 1.5 * BEAT, sig, g * gl * 0.15, g * gr * 0.15)
            i = int(t * SR)
            m = min(len(sig), tr.n - i)
            if 0 <= i and m > 0:
                send_l[i:i + m] += sig[:m] * g * 0.6
                send_r[i:i + m] += sig[:m] * g * 0.6
        # bass: beat 1 (long) and the "and" of 3
        bg = float(ramp(E(t0), 0.6, 0.7))
        if bg > 0.01:
            for beat, length in ((0, 2.3), (2.5, 1.4)):
                sig = tone(hz(bass + 12), length * BEAT, [1, 0.28, 0.08], None)
                sig *= attack_release(len(sig), 0.008, length * BEAT - 0.08, 0.08) * np.exp(-np.arange(len(sig)) / SR / 1.2)
                tr.add(t0 + beat * BEAT, sig, 0.11 * bg, 0.11 * bg)
        # kick (beats 1 and 3) and a soft shaker on the off-beats
        kg = float(ramp(E(t0), 0.66, 0.72))
        hg = float(ramp(E(t0), 0.7, 0.8))
        for beat in (0, 2):
            if kg > 0.01:
                tt = np.arange(int(0.35 * SR)) / SR
                f = 46 + 70 * np.exp(-tt / 0.03)
                sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.14)
                tr.add(t0 + beat * BEAT, sig, 0.16 * kg, 0.16 * kg)
        for k in range(1, 8, 2):
            if hg > 0.01:
                noise = np.diff(np.diff(tr.rng.standard_normal(int(0.1 * SR) + 2)))
                sig = noise / 4 * np.exp(-np.arange(len(noise)) / SR / 0.022)
                pan = 0.25 if (k // 2) % 2 else -0.25
                g = 0.020 * hg * (1.0 if k % 4 == 3 else 0.7)
                tr.add(t0 + k * BEAT / 2 + tr.rng.normal(0, 0.003), sig, g * (1 - pan), g * (1 + pan))

    # end-screen melody: a bell tone, starting on the first bar line after the end screen begins
    if end_screen is not None:
        first = int(np.ceil((end_screen + 0.2) / BAR))
        for b in range(first, bars):
            for beat, length, note in MELODY[(b - first) % len(MELODY)]:
                t = b * BAR + beat * BEAT
                sig = tone(hz(note), max(1.2, length * BEAT + 0.8), [1, 0.18, 0.06, 0.02], 0.9)
                sig[: int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
                tr.add(t, sig, 0.055, 0.055)
                tr.add(t + 0.75 * BEAT, sig, 0.018, 0.008)
                i = int(t * SR)
                m = min(len(sig), tr.n - i)
                if m > 0:
                    send_l[i:i + m] += sig[:m] * 0.03
                    send_r[i:i + m] += sig[:m] * 0.03

    # reverb: decaying, slightly darkened noise; a different one per side for width
    ir_t = np.arange(int(2.4 * SR)) / SR
    irs = []
    for s in (11, 23):
        r = np.random.default_rng(s).standard_normal(len(ir_t)) * np.exp(-ir_t / 0.55)
        r = np.convolve(r, np.ones(6) / 6, mode="same")
        r[: int(0.02 * SR)] = 0  # a short pre-delay
        irs.append(r / np.sqrt(np.sum(r ** 2)))
    L = tr.L + 0.35 * convolve(send_l, irs[0])
    R = tr.R + 0.35 * convolve(send_r, irs[1])

    n = int(seconds * SR)
    L, R = L[:n], R[:n]
    g = duck_gain(spans, seconds)
    t = np.arange(n) / SR
    fade = np.clip(t / 1.5, 0, 1) * np.clip((seconds - t) / 3.0, 0, 1)
    return np.stack([L * g * fade, R * g * fade], axis=1), np.stack([L, R], axis=1)


def write_wav(path: Path, x: np.ndarray) -> None:
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def render(out: Path, seconds: float, energy: list[tuple[float, float]], spans: list[tuple[float, float]],
           end_screen: float | None, level_db: float) -> None:
    """level_db: RMS of the un-ducked music in dBFS (build.py puts it about 9 dB under the voice, so under the
    narration the music sits about 19 dB below it)."""
    mix, dry = compose(seconds, energy, spans, end_screen)
    body = dry[int(2 * SR):int((seconds - 4) * SR)]
    rms = np.sqrt(np.mean(body ** 2)) + 1e-12
    mix *= 10 ** (level_db / 20) / rms
    peak = np.max(np.abs(mix))
    if peak > 0.89:  # keep 1 dB of headroom without clipping
        mix *= 0.89 / peak
    write_wav(out, mix)


def default_energy(index: int, count: int, silent: bool) -> float:
    """How full the music is in each shot: sparse story, groove from the 4th shot, lift for the call to action."""
    if silent:
        return 1.0
    if index < 3:
        return (0.42, 0.45, 0.5)[index]
    if index == 3:
        return 0.7
    if index == count - 2:
        return 0.85
    return 0.76


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    energy = [(0, 0.42), (12, 0.7), (24, 0.76), (40, 0.85), (48, 1.0)]
    spans = [(s, s + 4) for s in np.arange(1.0, 44, 5.0)]
    render(args.out, 60, energy, spans, 48, -24)
    print(f"-> {args.out}")
