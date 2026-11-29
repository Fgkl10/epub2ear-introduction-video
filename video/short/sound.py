"""Music and sound effects for a short cut, from its timeline (what short.js exports as TIMELINE).

Everything is synthesized here from sines and noise, like make_music.py (whose helpers it uses): nothing to license.
The tempo and the sections come from the timeline, so the groove follows the picture:

    hook      intro: pad, pulsing bass, the kick comes in when the phone does
    problem   breakdown: dark pad, sub, ticking hats, glitches; a riser, then half a beat of silence before the drop
    logo ...  full: four-on-the-floor kick with sidechain pump, claps, hats, 16th-note plucks, octave bass
    cta       outro: pad, soft bass and a bell melody, then a fade

Each cue (hit, whoosh, tick, pop, glitch, riser, boom, thud, type, scan, tap, shimmer, gap) becomes an effect at its time.
There is no ducking: with no voice, the music is the main sound. render.py normalises the result to -14 LUFS.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from make_music import SR, Track, convolve, hz, tone, write_wav  # noqa: E402

# One chord per bar, in D major: Bm - G - D - A. (bass note, pad voices), MIDI.
PROG = [(35, [54, 59, 62, 66]), (31, [55, 59, 62, 67]), (38, [54, 57, 62, 66]), (33, [52, 57, 61, 64])]
# Outro bell melody, one list per bar: (beat, beats, note)
BELL = [[(0, 1, 78), (1, 1, 74), (2, 2, 71)], [(0, 1.5, 74), (1.5, .5, 76), (2, 2, 79)],
        [(0, 1, 78), (1, 1, 81), (2, 2, 78)], [(0, 3, 76), (3, 1, 73)]]
MODE = {"hook": "intro", "problem": "break", "cta": "outro"}

RNG = np.random.default_rng(11)


def env_exp(n: int, decay: float, attack: float = 0.002) -> np.ndarray:
    t = np.arange(n) / SR
    return np.minimum(1, t / attack) * np.exp(-t / decay)


def svf(x: np.ndarray, fc: np.ndarray, q: float = 0.7, mode: str = "band") -> np.ndarray:
    """State-variable filter with a moving cutoff (per sample)."""
    f = 2 * np.sin(np.pi * np.clip(fc, 20, SR / 6) / SR)
    low = band = 0.0
    out = np.empty_like(x)
    damp = 1 / q
    for i in range(len(x)):
        low += f[i] * band
        high = x[i] - low - damp * band
        band += f[i] * high
        out[i] = band if mode == "band" else (low if mode == "low" else high)
    return out


def noise(sec: float) -> np.ndarray:
    return RNG.standard_normal(int(sec * SR))


def sweep(sec: float, f0: float, f1: float) -> np.ndarray:
    n = int(sec * SR)
    return f0 * (f1 / f0) ** (np.arange(n) / max(n - 1, 1))


def sine_sweep(sec: float, f0: float, f1: float, decay: float | None = None) -> np.ndarray:
    f = sweep(sec, f0, f1)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR)
    return s * (env_exp(len(s), decay) if decay else 1)


# ------------------------------------------------------------------ instruments
def kick(gain=1.0):
    n = int(.42 * SR)
    t = np.arange(n) / SR
    f = 45 + 110 * np.exp(-t / .028)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .2)
    click = np.diff(RNG.standard_normal(n + 1)) * np.exp(-t / .002) * .25
    return np.tanh((body + click) * 1.6) * gain


def clap():
    n = int(.3 * SR)
    x = np.diff(RNG.standard_normal(n + 1))
    x = svf(x, np.full(n, 1500.0), q=1.2)
    t = np.arange(n) / SR
    e = np.zeros(n)
    for d in (0, .011, .022):
        e += (t >= d) * np.exp(-np.clip(t - d, 0, None) / (.012 if d < .02 else .11))
    return x * e


def hat(open_=False):
    n = int((.18 if open_ else .05) * SR)
    x = np.diff(np.diff(RNG.standard_normal(n + 2)))
    return x * env_exp(n, .06 if open_ else .014) * .25


def pluck(note, sec=.5):
    s = tone(hz(note), sec, [1, .5, .25, .12, .06], .12)
    s[: int(.002 * SR)] *= np.linspace(0, 1, int(.002 * SR))
    return s


def bass_note(note, sec):
    s = tone(hz(note), sec, [1, .55, .3, .18, .1, .05], None)
    n = len(s)
    e = np.minimum(1, np.arange(n) / (.004 * SR)) * np.clip((n - np.arange(n)) / (.03 * SR), 0, 1)
    return np.tanh(s * 1.4) * e


def pad_chord(voices, sec, bright):
    n = int(sec * SR)
    t = np.arange(n) / SR
    e = np.minimum(1, t / .25) * np.clip((sec - t) / .35, 0, 1)
    harm = [1, .4, .22, .12, .07] if bright else [1, .2, .05]
    L = np.zeros(n)
    R = np.zeros(n)
    for v in voices:
        ph = RNG.uniform(0, 6.28)
        L += tone(hz(v), sec, harm, None, -7, ph)[:n] * e
        R += tone(hz(v), sec, harm, None, +7, ph + 1)[:n] * e
    return L, R


def bell(note, sec):
    s = tone(hz(note), sec, [1, .0, .25, .0, .08], .7) + .3 * tone(hz(note) * 2.76, sec, [1], .25)
    s[: int(.003 * SR)] *= np.linspace(0, 1, int(.003 * SR))
    return s


# ------------------------------------------------------------------ effects
def fx_whoosh(sec=.55, up=True):
    n = int(sec * SR)
    x = noise(sec)
    p = np.linspace(0, 1, n)
    fc = 300 * (9000 / 300) ** (np.sin(np.pi * p) if up else p)
    y = svf(x, fc, q=1.6)
    return y * np.sin(np.pi * p) ** 1.5 * .5


def fx_hit():
    k = kick(1.2)
    n = int(.25 * SR)
    burst = svf(noise(.25), np.full(n, 2500.0), q=.6, mode="low") * env_exp(n, .05) * .9
    out = np.zeros(max(len(k), n))
    out[: len(k)] += k
    out[:n] += burst
    return out * .7


def fx_boom():
    sub = sine_sweep(2.2, 90, 32, .7)
    n = len(sub)
    crash = np.diff(noise(2.2 + 1 / SR)) * env_exp(n, .55) * .35
    return np.tanh((sub * 1.2 + crash) * 1.3)


def fx_thud():
    a = sine_sweep(.3, 110, 48, .1)
    b = sine_sweep(.12, 260, 180, .03) * .5
    a[: len(b)] += b
    c = np.diff(noise(.006 + 1 / SR)) * .6
    a[: len(c)] += c
    return np.tanh(a * 1.5) * .8


def fx_tick(f=2900):
    n = int(.05 * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * f * t) + .3 * np.sin(2 * np.pi * 2 * f * t)) * np.exp(-t / .01) * .35


def fx_pop(semi=0):
    s = sine_sweep(.12, 480 * 2 ** (semi / 12), 1100 * 2 ** (semi / 12), .04)
    return s * .4


def fx_type():
    n = int(.012 * SR)
    x = np.diff(noise(.012 + 1 / SR)) * env_exp(n, .002)
    return x * RNG.uniform(.08, .14)


def fx_glitch(big=False):
    sec = .45 if big else .2
    out = []
    while sum(len(o) for o in out) < sec * SR:
        m = int(RNG.uniform(.008, .03) * SR)
        kind = RNG.integers(3)
        t = np.arange(m) / SR
        if kind == 0:
            seg = np.sign(np.sin(2 * np.pi * RNG.uniform(150, 1800) * t))
        elif kind == 1:
            seg = np.repeat(RNG.uniform(-1, 1, m // 24 + 1), 24)[:m]
        else:
            seg = np.zeros(m)
        out.append(seg * RNG.uniform(.3, .9))
    x = np.concatenate(out)[: int(sec * SR)]
    return np.round(x * 6) / 6 * .3


def fx_riser(sec):
    n = int(sec * SR)
    p = np.linspace(0, 1, n)
    x = svf(noise(sec), 400 * (12000 / 400) ** p, q=1.2) * p ** 2
    s = sine_sweep(sec, 180, 1400) * p ** 3 * .25
    return (x * .7 + s)


def fx_scan(sec):
    n = int(sec * SR)
    p = np.linspace(0, 1, n)
    x = svf(noise(sec), 1500 + 5000 * p, q=4) * np.sin(np.pi * p) * .35
    s = np.sin(2 * np.pi * np.cumsum(sweep(sec, 600, 1800)) / SR) * np.sin(np.pi * p) * .06
    return x + s


def fx_shimmer():
    out = np.zeros(int(1.2 * SR))
    for k, note in enumerate([86, 90, 93, 98]):
        s = tone(hz(note), 1.0, [1, .2], .35) * .12
        i = int(k * .05 * SR)
        out[i:i + len(s)] += s[: len(out) - i]
    return out


# ------------------------------------------------------------------ the mix
def render(out: Path, tl: dict) -> None:
    dur = tl["duration"]
    beat = 60 / tl["bpm"]
    bar = 4 * beat
    total = dur + 2.5
    mus, drm, fx = Track(total, 3), Track(total, 5), Track(total, 9)
    send = np.zeros((2, mus.n))
    scenes = tl["scenes"]

    def scene_at(t):
        for s in scenes:
            if s["start"] - 1e-6 <= t < s["end"] - 1e-6:
                return s
        return scenes[-1]

    def mode(t):
        return MODE.get(scene_at(t)["type"], "full")

    def add(tr, t, sig, g, pan=0.0, rev=0.0):
        gl, gr = g * np.cos((pan + 1) * np.pi / 4) * 1.414, g * np.sin((pan + 1) * np.pi / 4) * 1.414
        tr.add(t, sig, gl, gr)
        if rev:
            i = int(t * SR)
            m = min(len(sig), mus.n - i)
            if i >= 0 and m > 0:
                send[0, i:i + m] += sig[:m] * gl * rev
                send[1, i:i + m] += sig[:m] * gr * rev

    kicks = []
    nbars = int(np.ceil(dur / bar))
    for b in range(nbars):
        t0 = b * bar
        bass, voices = PROG[b % 4]
        m = mode(t0 + .01)
        # pad (dark in the break, bright when full)
        L, R = pad_chord(voices, bar + .3, bright=m in ("full", "outro"))
        g = {"intro": .028, "break": .045, "full": .03, "outro": .034}[m]
        mus.add(t0, L, g, 0)
        mus.add(t0, R, 0, g)
        i = int(t0 * SR)
        send[0, i:i + len(L)] += L[: mus.n - i] * g * .5
        send[1, i:i + len(R)] += R[: mus.n - i] * g * .5
        for k in range(16):  # sixteenths
            t = t0 + k * beat / 4
            mk = mode(t + .001)
            sc = scene_at(t + .001)
            into = (t - sc["start"]) / beat
            # bass
            if mk in ("intro", "full") and k % 2 == 0:
                note = bass + 12 + (12 if (mk == "full" and k % 4 == 2) else 0)
                add(mus, t, bass_note(note, beat / 2 * .9), .13 if mk == "full" else .10)
            if mk == "break" and k == 0:
                add(mus, t, bass_note(bass + 12, bar * .98) * np.exp(-np.arange(int(bar * .98 * SR)) / SR / 2.5), .14)
            if mk == "outro" and k in (0, 8):
                add(mus, t, bass_note(bass + 12, beat * 1.9), .08)
            # plucks
            if mk == "full":
                up = sorted(voices)
                note = up[[0, 2, 1, 3, 2, 1, 3, 0][k % 8]] + 12
                add(mus, t, pluck(note), .045 * (1.0 if k % 2 == 0 else .7), pan=-.35 if k % 2 else .35, rev=.5)
            elif mk == "intro" and k % 2 == 0 and into >= 4:
                add(mus, t, pluck(sorted(voices)[(k // 2) % 4] + 12), .035, pan=.3 if k % 4 else -.3, rev=.6)
            # drums
            if mk == "full":
                if k % 4 == 0:
                    add(drm, t, kick(), .55)
                    kicks.append(t)
                if k in (4, 12):
                    add(drm, t, clap(), .5, rev=.25)
                if k % 4 == 2:
                    add(drm, t, hat(open_=True), .5, pan=.2)
                elif k % 2 == 1:
                    add(drm, t, hat(), .35, pan=-.2)
            elif mk == "intro" and into >= 4:
                if k % 4 == 0:
                    add(drm, t, kick(), .45)
                    kicks.append(t)
                if k % 4 == 2:
                    add(drm, t, hat(), .4)
            elif mk == "break":
                add(drm, t, hat(), .2 + .12 * (k % 4 == 0), pan=.3 if k % 2 else -.3)
            elif mk == "outro" and k % 4 == 2:
                add(drm, t, hat(), .18)
        if m == "outro":
            first = next(s["start"] for s in scenes if s["type"] == "cta")
            idx = int(round((t0 - first) / bar))
            for bt, ln, note in BELL[idx % 4]:
                add(mus, t0 + bt * beat, bell(note, ln * beat + 1.0), .07, pan=.15, rev=.9)

    # sidechain pump on the music (not the drums or the effects)
    tt = np.arange(mus.n) / SR
    pump = np.ones(mus.n)
    for k in kicks:
        i = int(k * SR)
        j = min(mus.n, i + int(beat * SR))
        pump[i:j] = np.minimum(pump[i:j], 1 - .5 * np.exp(-(tt[i:j] - k) / .09))
    mus.L *= pump
    mus.R *= pump

    # effects
    for c in tl["cues"]:
        t, k = c["t"], c["k"]
        if k == "hit":
            add(fx, t, fx_hit(), .35 if c.get("soft") else .6, rev=.2)
        elif k == "boom":
            add(fx, t, fx_boom(), .9, rev=.5)
            add(drm, t, kick(1.3), .7)
        elif k == "whoosh":
            add(fx, t - .35, fx_whoosh(.6), .55, pan=.2, rev=.3)
        elif k == "whoosh_s":
            add(fx, t - .2, fx_whoosh(.35), .35, pan=-.2, rev=.2)
        elif k == "tick":
            add(fx, t, fx_tick(2600 + 300 * (c.get("i", 0) % 4)), .7, rev=.2)
        elif k == "pop":
            add(fx, t, fx_pop(3 * c.get("i", 0)), .75, rev=.25)
        elif k == "tap":
            add(fx, t, fx_pop(12), .5)
        elif k == "type":
            add(fx, t, fx_type(), 1.0, pan=RNG.uniform(-.3, .3))
        elif k == "glitch":
            add(fx, t, fx_glitch(bool(c.get("big"))), .8 if c.get("big") else .6, pan=RNG.uniform(-.4, .4))
        elif k == "thud":
            add(fx, t, fx_thud(), .8, rev=.25)
        elif k == "riser":
            add(fx, t, fx_riser(c["dur"]), .5, rev=.4)
        elif k == "scan":
            add(fx, t, fx_scan(c["dur"]), .6, rev=.2)
        elif k == "shimmer":
            add(fx, t, fx_shimmer(), 1.0, rev=.8)

    # reverb
    ir_t = np.arange(int(1.8 * SR)) / SR
    irs = []
    for s in (13, 29):
        r = np.random.default_rng(s).standard_normal(len(ir_t)) * np.exp(-ir_t / .4)
        r = np.convolve(r, np.ones(8) / 8, mode="same")
        r[: int(.015 * SR)] = 0
        irs.append(r / np.sqrt(np.sum(r ** 2)))
    L = mus.L + drm.L + fx.L + .3 * convolve(send[0], irs[0])
    R = mus.R + drm.R + fx.R + .3 * convolve(send[1], irs[1])

    # silence before the drop (music and drums; effects tails ring through)
    for c in tl["cues"]:
        if c["k"] == "gap":
            i, j = int(c["t"] * SR), int((c["t"] + c["dur"]) * SR)
            g = np.ones(len(L))
            g[i:j] = 0
            f = int(.01 * SR)
            g[i - f:i] = np.linspace(1, 0, f)
            music = np.stack([mus.L + drm.L, mus.R + drm.R])
            L -= music[0] * (1 - g)
            R -= music[1] * (1 - g)

    n = int(dur * SR)
    t = np.arange(n) / SR
    fade = np.clip(t / .02, 0, 1) * np.clip((dur - t) / 1.2, 0, 1)
    mix = np.stack([L[:n] * fade, R[:n] * fade], axis=1)
    mix = np.tanh(mix * 1.2) / 1.2  # gentle soft clip; loudnorm sets the level afterwards
    mix *= .89 / max(np.max(np.abs(mix)), 1e-9)
    write_wav(out, mix)
