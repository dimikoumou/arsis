"""The website's three demo songs, made here from nothing (no samples), so nobody else owns a part of them.

    python3 site/songs/make.py [house dnb techno]      -> /tmp/remix/<name>.wav
"""
import json
import sys

import numpy as np
import scipy.signal as ss
import soundfile as sf
from numba import njit

SR = 44100
R = np.random.default_rng(7)
hz = lambda n: 440 * 2 ** ((n - 69) / 12)


@njit(cache=False)
def svf(x, fc, q, mode):
    """A filter whose cutoff may move on every sample. 0 low, 1 band, 2 high."""
    y = np.empty_like(x)
    a = b = 0.0
    k = 1 / q
    for i in range(len(x)):
        g = np.tan(np.pi * min(fc[i], 20000.0) / 44100)
        a1 = 1 / (1 + g * (g + k))
        v3 = x[i] - b
        v1 = a1 * a + g * a1 * v3
        v2 = b + g * v1
        a = 2 * v1 - a
        b = 2 * v2 - b
        y[i] = v2 if mode == 0 else v1 if mode == 1 else x[i] - k * v1 - v2
    return y


def filt(x, fc, q=.75, mode=0):
    fc = np.broadcast_to(np.asarray(fc, float), (len(x),)).copy()
    return svf(np.ascontiguousarray(x, dtype=float), fc, float(q), mode)


def lin(n, *pts):
    p, v = zip(*pts)
    return np.interp(np.arange(n), np.array(p) * n, v)


def saw(f, n, ph=None):
    f = np.broadcast_to(f, (n,)) / SR
    p = (np.cumsum(f) + (R.random() if ph is None else ph)) % 1
    y = 2 * p - 1
    w = p < f
    t = p[w] / f[w]
    y[w] -= t + t - t * t - 1
    w = p > 1 - f
    t = (p[w] - 1) / f[w]
    y[w] -= t * t + t + t + 1
    return y


def adsr(n, a, d, s, r, hold):
    t = np.arange(n) / SR
    e = np.where(t < a, t / a, s + (1 - s) * np.exp(-(t - a) / d))
    return e * np.where(t > hold, np.exp(-(t - hold) / r), 1)


def pan(x, p):
    return np.stack([x * np.cos((p + 1) * np.pi / 4), x * np.sin((p + 1) * np.pi / 4)], 1)


def room(sec, bright=7000, pre=.012):
    n = int(sec * SR)
    x = R.standard_normal((n, 2)) * np.exp(-np.arange(n) / SR * 6.9 / sec)[:, None]
    x = np.stack([ss.sosfilt(ss.butter(2, [260, bright], "band", fs=SR, output="sos"), x[:, c]) for c in (0, 1)], 1)
    return np.concatenate([np.zeros((int(pre * SR), 2)), x / np.sqrt((x ** 2).sum(0))])


class Song:
    def __init__(s, bpm, parts, tail=1.5):
        s.bpm, s.beat, s.bar = bpm, 60 / bpm, 240 / bpm
        s.parts, b = [], 0
        for name, n in parts:
            s.parts.append((name, b, b + n))
            b += n
        s.bars, s.n = b, int((b * s.bar + tail) * SR)
        s.bus = {}

    def at(s, bar, step=0.0):
        return int(round((bar + step / 16) * s.bar * SR))

    def put(s, bus, x, i, g=1.0):
        b = s.bus.setdefault(bus, np.zeros((s.n, 2)))
        if x.ndim == 1:
            x = np.stack([x, x], 1) * .7071
        e = min(s.n, i + len(x))
        if i < e:
            b[i:e] += x[:e - i] * g

    def rev(s, bus, sec, wet, bright=7000):
        b, h = s.bus[bus], room(sec, bright)
        s.bus[bus] = b + np.stack([ss.fftconvolve(b[:, c], h[:, c])[:s.n] for c in (0, 1)], 1) * wet

    def echo(s, bus, steps, fb, wet, lo=400, hi=5000):
        b = s.bus[bus]
        d = int(steps / 16 * s.bar * SR)
        sos = ss.butter(1, [lo, hi], "band", fs=SR, output="sos")
        t, out = b, b.copy()
        for k in range(6):
            t = np.concatenate([np.zeros((d, 2)), t[:-d]])[:, ::-1] * (wet if k == 0 else fb)
            t = ss.sosfilt(sos, t, axis=0)
            out += t
        s.bus[bus] = out

    def auto(s, *pts):
        """A curve over the song, given in bars."""
        p, v = zip(*pts)
        return np.interp(np.arange(s.n), [s.at(x) for x in p], v)

    def duck(s, hits, depth, rel):
        g = np.ones(s.n)
        n = int(rel * SR)
        t = np.arange(n) / n
        c = 1 - depth * (1 - t) ** 1.6
        c[:80] = np.linspace(1, c[80], 80)
        for i in hits:
            e = min(s.n, i + n)
            g[i:e] = np.minimum(g[i:e], c[:e - i])
        return g


# ---- drums
def kick(top=190, low=48, length=.34, click=.5, drive=1.6):
    n = int(length * SR)
    t = np.arange(n) / SR
    f = low + (top - low) * np.exp(-t / .022) + 900 * np.exp(-t / .0022)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (length * .48)) * np.minimum(1, (length - t) / .03)
    c = R.standard_normal(n) * np.exp(-t / .0028)
    x = np.tanh(x * drive) / np.tanh(drive) + ss.sosfilt(ss.butter(2, 2500, "high", fs=SR, output="sos"), c) * click
    return x


def noise(n, lo, hi):
    return ss.sosfilt(ss.butter(2, [lo, hi], "band", fs=SR, output="sos"), R.standard_normal(n))


def clap():
    n = int(.26 * SR)
    t = np.arange(n) / SR
    e = sum(np.where(t >= d, np.exp(-(t - d) / .006), 0) for d in (0, .011, .021)) + np.where(t > .028, np.exp(-(t - .028) / .06), 0)
    return noise(n, 900, 8500) * e * .9


def snare(tone=195, body=.8, tail=.085):
    n = int(.3 * SR)
    t = np.arange(n) / SR
    f = tone * (1 + .9 * np.exp(-t / .008))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .055) * body
    x += noise(n, 1400, 13000) * np.exp(-t / tail) * .75 + noise(n, 3500, 16000) * np.exp(-t / .006) * .8
    return np.tanh(x * 1.5)


def hat(length, lo=7500):
    n = int(length * 6 * SR)
    t = np.arange(n) / SR
    m = sum(ss.square(2 * np.pi * f * t + R.random() * 6) for f in (3211, 4517, 5333, 6101, 7937, 9241)) / 6
    x = m * .5 + R.standard_normal(n) * .6
    return ss.sosfilt(ss.butter(4, lo, "high", fs=SR, output="sos"), x) * np.exp(-t / length) * np.minimum(1, t / .0006)


def ride():
    n = int(.5 * SR)
    t = np.arange(n) / SR
    x = sum(np.sin(2 * np.pi * f * t + R.random() * 6) for f in (3120, 4130, 5021, 5987, 7411, 8803, 10331)) / 5
    return ss.sosfilt(ss.butter(2, 4500, "high", fs=SR, output="sos"), x + R.standard_normal(n) * .25) * np.exp(-t / .16)


def shaker(n=int(.09 * SR)):
    t = np.arange(n) / n
    return noise(n, 5000, 14000) * np.sin(np.pi * t) ** 1.5


# ---- effects
def riser(n, tone=None):
    x = filt(R.standard_normal(n), np.geomspace(350, 11000, n), 2.2, 1)
    if tone:
        x = x + .35 * filt(saw(np.geomspace(tone, tone * 4, n), n), np.geomspace(500, 9000, n), 1.2)
    e = np.linspace(0, 1, n) ** 1.8
    return np.stack([x, np.roll(x, 900)], 1) * e[:, None]


def crash(sec=2.6):
    n = int(sec * SR)
    t = np.arange(n) / SR
    return np.stack([ss.sosfilt(ss.butter(2, 3200, "high", fs=SR, output="sos"), R.standard_normal(n)) * np.exp(-t / (sec / 4.5)) for _ in (0, 1)], 1)


def boom():
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * np.cumsum(38 + 60 * np.exp(-t / .12)) / SR) * np.exp(-t / .45)


# ---- instruments
def superchord(notes, n, voices=7, wide=.011):
    out = np.zeros((n, 2))
    for m in notes:
        for v in range(voices):
            d = (v - (voices - 1) / 2) / ((voices - 1) / 2)
            out += pan(saw(hz(m) * (1 + d * wide), n), d * .85)
    return out / (len(notes) * voices) ** .5


def lp2(x, fc, q=.8):
    return np.stack([filt(x[:, c], fc, q) for c in (0, 1)], 1)


def piano(m, n, vel=1.0):
    """Bright, a bit like the old house pianos: decaying partials and a hammer."""
    t = np.arange(n) / SR
    f = hz(m)
    x = sum(np.sin(2 * np.pi * f * k * (1 + .0004 * k * k) * t + R.random() * 6) * np.exp(-t * (1.6 + .9 * k)) / k ** (1.25 - .25 * vel)
            for k in range(1, 15) if f * k < 15000)
    return (x + noise(n, 1500, 7000) * np.exp(-t / .006) * .5) * np.minimum(1, t / .002)


VOW = {"a": ((800, 1.0), (1200, .7), (2700, .35), (3600, .2)), "o": ((480, 1.0), (850, .6), (2600, .22), (3400, .12)),
       "e": ((500, 1.0), (1850, .5), (2550, .35), (3500, .2)), "u": ((350, 1.0), (700, .4), (2500, .12), (3400, .08))}


def voice(m, n, v="a", to=None):
    """A sung vowel: three slightly different throats."""
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    for k in range(3):
        f = hz(m) * (1 + .006 * np.sin(2 * np.pi * (5.1 + k * .4) * t + k) * np.minimum(1, t / .25)) * (1 + (k - 1) * .005)
        f = f * (1 - .04 * np.exp(-t / .03))
        s = saw(f, n) + noise(n, 1500, 9000) * .12
        a, b, mix = VOW[v], VOW[to or v], np.minimum(1, t / (n / SR) * 1.4)
        x = sum(filt(s, fa + (fb - fa) * mix, 9, 1) * (ga + (gb - ga) * mix) for (fa, ga), (fb, gb) in zip(a, b))
        out += pan(x, (k - 1) * .7)
    out /= np.sqrt((out ** 2).mean()) * 3 + 1e-9
    return out * (np.minimum(1, t / .012) * np.minimum(1, (n / SR - t) / .05))[:, None] * .5


def acid(notes, s, bars, cut, res=7.0, drive=2.4):
    """One line of 16ths over `bars`: (note or None, accent, slide). A saw through a squelching filter."""
    n = int(bars * s.bar * SR)
    f, env, acc = np.zeros(n), np.zeros(n), np.zeros(n)
    st = s.bar / 16 * SR
    last = 45
    for i in range(int(bars * 16)):
        a, b = int(i * st), min(n, int((i + 1) * st))
        note, ac, sl = notes[i % len(notes)]
        k = np.arange(b - a) / SR
        if note is None:
            f[a:b] = hz(last)
            continue
        f[a:b] = hz(note) + ((hz(last) - hz(note)) * np.exp(-k / .02) if sl else 0)
        env[a:b] = np.minimum(1, k / .002) * np.where(k > st / SR * (.98 if sl else .55), np.exp(-(k - st / SR * .55) / .01), 1)
        acc[a:b] = np.exp(-k / (.05 if ac else .09)) * (1.5 if ac else .8)
        last = note
    x = filt(saw(f, n), np.clip(cut * (1 + 3.2 * acc), 90, 14000), res)
    return np.tanh(x * env * (1 + .25 * acc) * drive) * .5


# ---- finishing
def master(s, gains, ref, loud=-10.5):
    from bal import B
    import scipy.ndimage as nd
    y = np.zeros((s.n, 2))
    for k, db in gains.items():                           # how loud each part is where it plays (dB, one-second average)
        r = np.sqrt(np.maximum(nd.uniform_filter1d((s.bus[k] ** 2).mean(1), SR), 0))
        y += s.bus[k] * 10 ** (db / 20) / np.percentile(r[r > r.max() * .1], 85)
    y = ss.sosfilt(ss.butter(2, 28, "high", fs=SR, output="sos"), y, axis=0)
    lo = ss.sosfiltfilt(ss.butter(2, 130, "low", fs=SR, output="sos"), y, axis=0)       # the bottom in the middle
    y = y - lo + lo.mean(1, keepdims=True)
    mix, g = y, np.zeros(len(B))
    f0 = [np.sqrt(max(a, 30) * b) for a, b in B]
    for _ in range(5):                                                                 # gently towards real club records
        g = np.clip(g + .6 * (ref - balance(mix)), -5, 5)
        h = ss.firwin2(4095, [0, *f0, 14000, SR / 2], 10 ** (np.array([g[0], *g, min(g[-1], 3), 0]) / 20), fs=SR)
        mix = np.stack([ss.fftconvolve(y[:, c], h, "same") for c in (0, 1)], 1)
    y = mix
    for _ in range(3):
        top = np.percentile(np.sqrt(np.maximum(nd.uniform_filter1d((y ** 2).mean(1), SR), 0)), 90)
        y = y * 10 ** (loud / 20) / top
        y = np.tanh(y * 1.05) / 1.05
        p = np.abs(y).max(1)
        w = int(.003 * SR)
        q = np.minimum(1, .9 / np.maximum(nd.maximum_filter1d(p, 2 * w + 1), 1e-9))
        y = y * nd.uniform_filter1d(nd.minimum_filter1d(q, 2 * w + 1), 2 * w + 1)[:, None]
    y[-int(.6 * SR):] *= np.linspace(1, 0, int(.6 * SR))[:, None]
    print("  eq", np.round(g, 1).tolist())
    print("  got ", np.round(balance(y), 1).tolist())
    print("  club", np.round(ref, 1).tolist())
    return np.clip(y, -.95, .95)


def balance(y):
    from bal import B
    x = ss.resample_poly(y.mean(1), 1, 2)
    f, _, S = ss.stft(x, SR // 2, nperseg=4096, noverlap=2048)
    P = np.abs(S) ** 2
    e = P.sum(0)
    P = P[:, e > np.percentile(e, 60)]
    p = np.array([P[(f >= a) & (f < b)].sum() for a, b in B])
    return 10 * np.log10(p / p.sum())


def house():
    s = Song(126, [("Intro", 8), ("Groove", 16), ("Break", 8), ("Build", 8), ("Drop", 16), ("Break", 8), ("Build", 8), ("Drop", 16), ("Outro", 8)])
    P = s.parts
    K, C, H, OH, SH, CR = kick(), clap(), hat(.018), hat(.07, 6500), shaker(), crash()
    CH = [(57, 60, 64, 67), (53, 57, 60, 64), (60, 64, 67, 71), (55, 59, 62, 64)]          # Am7 Fmaj7 Cmaj7 G6
    ROOT = [33, 29, 36, 31]
    hits = []
    for nm, a, b in P:
        for bar in range(a, b):
            last = bar == b - 1
            full, drums = nm == "Drop", nm in ("Intro", "Groove", "Drop", "Outro")
            for q in range(4):
                if drums and not (last and q == 3 and nm != "Intro" and nm != "Outro"):
                    s.put("kick", K, s.at(bar, q * 4)); hits.append(s.at(bar, q * 4))
                if drums and q % 2 and not (nm == "Intro" and bar < 4) and not (nm == "Outro" and bar >= b - 4):
                    s.put("clap", C, s.at(bar, q * 4))
                if drums:
                    s.put("hat", pan(OH, .15), s.at(bar, q * 4 + 2), .8 if nm != "Intro" or bar >= 4 else .5)
            for i in range(16):
                sw = .22 if i % 2 else 0
                if drums and nm != "Outro":
                    s.put("hat", pan(H, -.3), s.at(bar, i + sw), (.5, .22, .34, .28)[i % 4])
                if full or (nm == "Groove" and bar >= a + 8):
                    s.put("hat", pan(SH, .5), s.at(bar, i + sw), (.3, .5, .35, .6)[i % 4])
            if nm == "Build":
                p = bar - a
                for i in range(0, 16, 4 if p < 4 else 2 if p < 6 else 1):
                    s.put("clap", C, s.at(bar, i), (.25 + .75 * (p * 16 + i) / 128) * .8)
            # bass: off the kick, with a little answer at the end of the bar
            r = ROOT[bar % 4]
            if nm in ("Groove", "Drop"):
                for st, nt, ln in ((2, 0, 1.6), (6, 0, 1.4), (7.2, 12, .8), (10, 0, 1.6), (13, 7, .8), (14, 12, 1.3)):
                    n = int(ln / 16 * s.bar * SR)
                    f = hz(r + 12 + nt)
                    t = np.arange(n) / SR
                    x = .7 * np.sin(2 * np.pi * f * t) + .55 * filt(saw(f, n) + saw(f * 1.006, n), 350 + (2600 if full else 1500) * np.exp(-t / .055), 1.8)
                    s.put("bass", np.tanh(x * 1.3) * np.minimum(1, t / .003) * np.minimum(1, (n / SR - t) / .012), s.at(bar, st))
            # piano
            on = nm in ("Break", "Build", "Drop") or (nm == "Groove" and bar >= a + 8)
            if on:
                c = CH[bar % 4]
                hitsp = ((0, 3), (3, 3), (6, 3), (10, 2), (12, 4)) if nm != "Break" or bar >= a + 4 else ((0, 8), (8, 8))
                for st, ln in hitsp:
                    n = int((ln + 5) / 16 * s.bar * SR)
                    for j, m in enumerate((*c, c[0] + 12)):
                        s.put("piano", pan(piano(m + (12 if j == 0 else 0), n, .9), (j - 2) * .25), s.at(bar, st), .5 if nm == "Groove" else 1)
            # wide chords and the hook
            if nm in ("Build", "Drop") or (nm == "Break" and bar >= a + 4):
                n = int(s.bar * SR)
                s.put("super", superchord([m for m in CH[bar % 4]] + [CH[bar % 4][0] + 12], n) * adsr(n, .01, .3, .75, .05, s.bar * .97)[:, None], s.at(bar))
            if full or (nm == "Break" and bar >= a + 2 and P.index((nm, a, b)) > 3):
                HOOK = [[(0, 76, 3, "a"), (3, 74, 2, "a"), (6, 72, 3, "o"), (10, 69, 2, "a"), (12, 72, 4, "e")],
                        [(0, 72, 3, "a"), (3, 69, 2, "a"), (6, 72, 3, "o"), (12, 74, 4, "e")],
                        [(0, 76, 3, "a"), (3, 74, 2, "a"), (6, 72, 3, "o"), (10, 74, 2, "a"), (12, 79, 4, "e")],
                        [(0, 74, 6, "a"), (8, 71, 3, "o"), (12, 74, 4, "e")]][bar % 4]
                for st, m, ln, v in HOOK:
                    s.put("vox", voice(m, int(ln / 16 * s.bar * SR * .95), v, "a"), s.at(bar, st))
        if nm in ("Groove", "Drop", "Break", "Outro"):
            s.put("fx", CR, s.at(a), 1 if nm == "Drop" else .5)
        if nm == "Drop":
            s.put("sub", boom(), s.at(a), .5)
        if nm == "Build":
            s.put("fx", riser(int((b - a) * s.bar * SR), 220), s.at(a), .9)
    cut = s.auto((0, 900), (32, 700), (40, 9000), (40.01, 7500), (56, 7500), (60, 900), (64, 700), (72, 9500), (72.01, 9000), (88, 9000), (96, 900))
    s.bus["super"] = lp2(s.bus["super"], cut, .9)
    pc = s.auto((0, 900), (16, 900), (24, 5000), (24.01, 2500), (40, 12000), (56, 12000), (56.01, 3000), (72, 14000), (96, 14000))
    s.bus["piano"] = lp2(s.bus["piano"], pc, .7)
    d = s.duck(hits, .85, s.beat * .8)[:, None]
    s.rev("clap", .7, .35); s.rev("piano", 1.6, .4); s.rev("super", 2.2, .5); s.echo("vox", 3, .45, .4); s.rev("vox", 2.4, .55); s.rev("fx", 2.5, .4)
    for k, g in (("bass", d), ("super", d), ("piano", .35 + .65 * d), ("vox", .5 + .5 * d), ("fx", .4 + .6 * d)):
        s.bus[k] = s.bus[k] * g
    return s, dict(kick=-11, clap=-21, hat=-24, bass=-15, piano=-17.5, super=-17, vox=-18.5, fx=-23, sub=-24)


def dnb():
    s = Song(174, [("Intro", 16), ("Break", 16), ("Build", 8), ("Drop", 32), ("Break", 16), ("Build", 8), ("Drop", 32), ("Outro", 16)])
    P = s.parts
    K, S, G, H, OH, RD, CR = kick(230, 52, .22, .7, 2.0), snare(), snare(230, .3, .035), hat(.014), hat(.055, 6500), ride(), crash(2.8)
    CH = [(53, 60, 63, 67, 72), (49, 56, 60, 63, 68), (56, 63, 67, 70, 75), (51, 58, 62, 65, 70)]      # Fm9 Dbmaj7 Abmaj7 Eb
    ROOT = [29, 25, 32, 27]
    hits = []
    for nm, a, b in P:
        full, drums = nm == "Drop", nm in ("Intro", "Drop", "Outro")
        for bar in range(a, b):
            p, ph = bar - a, (bar - a) % 8
            late = True
            if drums:
                ks = (0, 10) if ph % 2 == 0 else (0, 7, 10) if full else (0, 10)
                if ph == 7 and full:
                    ks = (0, 6, 10, 14.0)
                if nm == "Intro":
                    ks = (0, 8, 10)                 # simpler, so another song mixes in easily
                for k in ks:
                    s.put("kick", K, s.at(bar, k)); hits.append(s.at(bar, k))
                if late:
                    for k in (4, 12):
                        s.put("snare", S, s.at(bar, k)); hits.append(s.at(bar, k))
                    if full or (nm == "Intro" and p >= 8):
                        for k, g in ((7, .3), (9, .42), (15, .3)) if ph % 2 else ((9, .4), (14.5, .22)):
                            s.put("snare", pan(G, .2), s.at(bar, k), g)
                    if full and ph == 7:
                        for k, g in ((13, .5), (14, .65), (15, .8)):
                            s.put("snare", S, s.at(bar, k), g)
                for i in range(16):
                    s.put("hat", pan(H, -.25 if i % 2 else .25), s.at(bar, i + (.12 if i % 2 else 0)), (.55, .25, .45, .3)[i % 4] * (.7 if nm != "Drop" else 1))
                if full:
                    for i in (2, 6, 10, 14):
                        s.put("hat", pan(OH, .3), s.at(bar, i), .55)
                    if p >= 16:
                        for i in range(0, 16, 2):
                            s.put("ride", pan(RD, -.35), s.at(bar, i), .5 + .3 * (i % 4 == 0))
            if nm == "Build":
                for i in range(0, 16, 4 if p < 4 else 2 if p < 6 else 1):
                    s.put("snare", S, s.at(bar, i), .3 + .4 * (p * 16 + i) / 128)
            r = ROOT[(bar // 2) % 4]
            c = CH[(bar // 2) % 4]
            if full:                                     # a moving, growling bass over a plain low one
                for st, ln, nt, w in (((0, 3.6, 0, .4), (6, 1.5, 0, 2), (8, 2, 12, 4), (10.5, 3, 0, 3), (14, 1.8, 7, 6)) if ph % 2 == 0 else
                                      ((0, 2.6, 0, 3), (3, 2.6, 0, .6), (7, 2, 7, 4), (10, 2, 0, 8), (13, 2.6, 12, 3))):
                    n = int(ln / 16 * s.bar * SR)
                    t = np.arange(n) / SR
                    f = hz(r + 12 + nt)
                    x = saw(f * .994, n) + saw(f * 1.006, n) + .7 * saw(f * 2.01, n)
                    x = filt(x, 420 + 2300 * (.5 - .5 * np.cos(2 * np.pi * w / s.beat / 2 * t)), 2.6)
                    e = np.minimum(1, t / .004) * np.minimum(1, (n / SR - t) / .015)
                    s.put("growl", np.tanh(x * 1.7) * e, s.at(bar, st))
                    s.put("sub", np.sin(2 * np.pi * hz(r + 12 + (nt if nt < 7 else 0)) * t) * e, s.at(bar, st))
            if nm in ("Break", "Build", "Drop") or (nm == "Intro" and p >= 0):
                n = int(s.bar * SR)
                s.put("pad", superchord(c, n, 5, .008), s.at(bar))
            # a plucked line that runs through the whole song
            if nm in ("Build", "Drop") or (nm == "Intro" and p >= 8) or (nm == "Outro" and p < 8):
                for i, k in enumerate((0, 2, 4, 1, 3, 2, 4, 3) if bar % 2 == 0 else (4, 2, 3, 1, 2, 0, 3, 4)):
                    n = int(.3 * SR)
                    t = np.arange(n) / SR
                    m = c[k] + 12
                    x = filt(saw(hz(m), n) + ss.square(2 * np.pi * hz(m) * t, .3) * .5, 500 + 5500 * np.exp(-t / .05), 1.5) * np.exp(-t / .11)
                    s.put("pluck", pan(x, (-.5, .5)[i % 2]), s.at(bar, i * 2))
            if (nm == "Break" and p >= 4) or (full and p >= 16):
                HOOK = {0: ((0, 72, 6, "a", "o"), (8, 75, 6, "a", "e")), 1: ((0, 75, 4, "o", "a"), (6, 72, 8, "a", "o")),
                        2: ((0, 72, 6, "a", "o"), (8, 68, 6, "o", "a")), 3: ((0, 70, 12, "a", "u"),),
                        4: ((0, 75, 6, "a", "e"), (8, 79, 6, "a", "e")), 5: ((0, 77, 4, "a", "o"), (6, 75, 8, "a", "o")),
                        6: ((0, 74, 6, "a", "o"), (8, 70, 6, "o", "a")), 7: ((0, 72, 14, "a", "u"),)}[bar % 8]
                for st, m, ln, v, w in HOOK:
                    s.put("vox", voice(m, int(ln / 16 * s.bar * SR * .96), v, w), s.at(bar, st))
        s.put("fx", CR, s.at(a), 1 if full else .5)
        if full:
            s.put("sub", boom(), s.at(a), .7)
        if nm == "Build":
            s.put("fx", riser(int((b - a) * s.bar * SR), 175), s.at(a), 1)
    s.bus["pad"] = lp2(s.bus["pad"], s.auto((0, 500), (16, 1200), (32, 1600), (32.01, 3000), (40, 9000), (40.01, 3000), (72, 3500), (72.01, 1200), (88, 2500), (96, 9500), (96.01, 3500), (128, 4500), (144, 500)), .8)
    s.bus["pluck"] = lp2(s.bus["pluck"], s.auto((0, 700), (16, 1200), (32, 2500), (32.01, 5000), (40, 12000), (128, 12000), (136, 600), (144, 500)), .8)
    d = s.duck(hits, .75, .13)[:, None]
    s.rev("snare", .6, .22, 9000); s.rev("pad", 2.6, .7); s.echo("pluck", 3, .5, .5); s.rev("pluck", 1.8, .4); s.echo("vox", 6, .4, .35); s.rev("vox", 3, .8); s.rev("fx", 2.6, .4)
    for k in ("growl", "sub", "pad"):
        s.bus[k] = s.bus[k] * d
    for k in ("pluck", "vox", "fx"):
        s.bus[k] = s.bus[k] * (.45 + .55 * d)
    return s, dict(kick=-13, snare=-15.5, hat=-25, ride=-29, growl=-17, sub=-14, pad=-19, pluck=-21, vox=-20, fx=-24)


def techno():
    s = Song(134, [("Intro", 16), ("Groove", 16), ("Break", 8), ("Build", 8), ("Drop", 16), ("Break", 8), ("Build", 8), ("Drop", 16), ("Outro", 8)])
    P = s.parts
    K, C, H, OH, RD, CR = kick(210, 46, .3, .75, 3.2), clap(), hat(.013), hat(.075, 6000), ride(), crash(2.4)
    A = 45
    L1 = [(A, 1, 0), (A, 0, 0), (A + 12, 0, 1), (None, 0, 0), (A, 0, 0), (A + 3, 1, 0), (A, 0, 1), (A + 12, 0, 0),
          (None, 0, 0), (A, 1, 0), (A + 7, 0, 1), (A + 6, 0, 0), (A, 0, 0), (None, 0, 0), (A + 10, 1, 1), (A + 12, 0, 0)]
    L2 = L1[:12] + [(A + 15, 1, 0), (A + 12, 0, 1), (A + 10, 0, 1), (A + 3, 1, 0)]
    hits = []
    stab_n = int(.42 * SR)
    t = np.arange(stab_n) / SR
    def stab(root):
        x = superchord([root, root + 3, root + 7, root + 10], stab_n, 3, .006)
        return lp2(x, 500 + 4200 * np.exp(-t / .07), 1.6) * (np.exp(-t / .13) * np.minimum(1, t / .002))[:, None]
    ST = {0: stab(57), 1: stab(62), 2: stab(64)}           # Am7, Dm7, Em7
    for nm, a, b in P:
        full, drums = nm == "Drop", nm in ("Intro", "Groove", "Drop", "Outro")
        for bar in range(a, b):
            p = bar - a
            hole = bar == b - 1 and nm in ("Groove", "Drop")
            for q in range(4):
                if drums and not (hole and q >= 2):
                    s.put("kick", K, s.at(bar, q * 4)); hits.append(s.at(bar, q * 4))
                if drums and (nm != "Intro" or p >= 8) and q % 2 and nm != "Outro":
                    s.put("clap", C, s.at(bar, q * 4), .8 if full else .5)
                if drums and (nm != "Intro" or p >= 4):
                    s.put("hat", pan(OH, .1), s.at(bar, q * 4 + 2), 1 if full else .6)
                if full:
                    s.put("ride", pan(RD, .35), s.at(bar, q * 4), .8); s.put("ride", pan(RD, .35), s.at(bar, q * 4 + 2), .6)
            if drums and (nm != "Outro" or p < 4):
                for i in range(16):
                    s.put("hat", pan(H, -.4), s.at(bar, i), (.35, .55, .3, .6)[i % 4] * (.6 if nm == "Intro" else 1))
            if nm in ("Groove", "Drop") or (nm == "Intro" and p >= 8):       # the rolling low end between the kicks
                for i in range(16):
                    if i % 4 == 0:
                        continue
                    n = int(.95 / 16 * s.bar * SR)
                    u = np.arange(n) / SR
                    m = 33 + (12 if i == 14 and bar % 2 else 0)
                    x = np.sin(2 * np.pi * hz(m) * u) + .5 * filt(saw(hz(m), n), 300 + 1400 * np.exp(-u / .03), 2)
                    s.put("bass", np.tanh(x * 1.4) * np.minimum(1, u / .003) * np.minimum(1, (n / SR - u) / .01), s.at(bar, i), (0, .75, 1, .85)[i % 4] * (.7 if nm == "Intro" else 1))
            if nm in ("Groove", "Break", "Build", "Drop") and (nm != "Groove" or p >= 8):
                for st, k in ((3, 0), (6, 0), (11, 1), (14, 0)) if bar % 4 != 3 else ((3, 2), (6, 2), (10, 1), (13, 0)):
                    s.put("stab", ST[k], s.at(bar, st), 1 if full else .7)
            if nm == "Build":
                for i in range(0, 16, 4 if p < 4 else 2 if p < 6 else 1):
                    s.put("clap", C, s.at(bar, i), .15 + .75 * (p * 16 + i) / 128)
            if nm in ("Break", "Build") and True:
                n = int(s.bar * SR)
                s.put("pad", superchord((45, 57, 60, 64, 67), n, 5, .007), s.at(bar))
            if (full or nm == "Break") and bar % 4 in (1, 3):
                s.put("vox", voice(57 if bar % 4 == 1 else 60, int(3 / 16 * s.bar * SR), "o", "a"), s.at(bar, 8)); s.put("vox", voice(57, int(2 / 16 * s.bar * SR), "e", "a"), s.at(bar, 12))
        s.put("fx", CR, s.at(a), 1 if full else .45)
        if full:
            s.put("sub", boom(), s.at(a), .6)
        if nm == "Build":
            s.put("fx", riser(int((b - a) * s.bar * SR), 110), s.at(a), 1.1)
    n = int(88 * s.bar * SR)
    cut = s.auto((0, 200), (16, 220), (32, 700), (32.01, 380), (40, 500), (48, 2400), (48.01, 900), (64, 2000), (64.01, 350), (72, 600), (80, 3000), (80.01, 1300), (96, 2800), (104, 300))
    line = [x for k in range(4) for x in (L2 if k == 3 else L1)]
    st = s.at(16)
    x = acid(line, s, 80, cut[st:st + int(80 * s.bar * SR)])
    s.put("acid", x, st)
    thin = s.auto((0, 40), (31.98, 40), (32, 260), (47.98, 260), (48, 40), (63.98, 40), (64, 260), (79.98, 260), (80, 40), (104, 40))
    for k in ("acid", "stab"):                             # no lows in the breaks, so that the drop has somewhere to go
        s.bus[k] = np.stack([filt(s.bus[k][:, c], thin, .7, 2) for c in (0, 1)], 1)
    s.bus["pad"] = lp2(s.bus["pad"], s.auto((0, 400), (32, 400), (48, 6000), (64, 400), (80, 7000), (96, 400)), .8)
    d = s.duck(hits, .8, s.beat * .7)[:, None]
    s.rev("clap", .9, .35); s.echo("stab", 3, .55, .55); s.rev("stab", 2.0, .5); s.echo("acid", 3, .3, .18); s.rev("pad", 3, .7); s.echo("vox", 3, .55, .6, 500, 3500); s.rev("vox", 2.6, .7); s.rev("fx", 2.6, .4)
    for k in ("bass", "pad"):
        s.bus[k] = s.bus[k] * d
    for k in ("acid", "stab", "vox", "fx"):
        s.bus[k] = s.bus[k] * (.35 + .65 * d)
    return s, dict(kick=-10, clap=-21, hat=-23, ride=-27, bass=-16, acid=-17, stab=-19.5, pad=-20, vox=-24, fx=-24, sub=-24)


if __name__ == "__main__":
    # the average balance of six club tracks: 20-60, 60-120, 120-250, 250-500, 500-1k, 1-2k, 2-4k, 4-8k, 8k up (dB)
    CLUB = np.array([-2.6, -5.8, -11.1, -16.6, -17.5, -18.1, -19.5, -19.2, -24.2])
    sys.path.insert(0, "/tmp/grid")
    light = CLUB + np.array([-2.5, 0, 0, 1, 1.5, 2, 2, 2, 2])            # a little lighter still: most people listen on a laptop
    light -= 10 * np.log10((10 ** (light / 10)).sum())
    for name in sys.argv[1:] or ("house", "dnb", "techno"):
        s, g = globals()[name]()
        print(name, round(s.bars * s.bar, 1), "s")
        sf.write(f"/tmp/remix/{name}.wav", master(s, g, light), SR, subtype="PCM_16")
        json.dump([(n, a * s.bar) for n, a, b in s.parts], open(f"/tmp/remix/{name}.json", "w"))
