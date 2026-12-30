"""Genre by ear: learned from the songs he tagged himself, used on the ones he didn't.

Two Fourier transforms. The first splits the sound into frequencies: how much bass, middle and top there is. The second
runs over the loudness of each band across four bars and says how often per bar something hits there: a kick four times a
bar is house or techno, twice with gaps is drum and bass, sixteen a bar in the top is a busy hi-hat. Counted per bar, not
per second, so the tempo doesn't smear it. (Known as fluctuation or rhythm patterns: Pampalk 2002, Lidy and Rauber 2005.)

Nothing is trained in advance and nothing leaves the Mac. How often it is right is measured on his own songs, never on
one by the same artist it learned from, and a guess is only used where that check came out well."""
from __future__ import annotations

import base64
import os
import re
import subprocess
import threading
import time

import numpy as np

from . import setlist

BROAD = {"", "music", "other", "misc", "unknown", "dance", "electronic", "electronica", "edm", "dance electronic", "electronic dance", "dance & electronic", "dance & edm",
         "club", "dj", "pop dance", "dance pop", "none", "genre"}
WIDE = [(30, 110), (110, 300), (300, 900), (900, 2800), (2800, 7000), (7000, 15000)]
STEPS, BARS, HARM = 48, 4, 16
SIZES = (24, 24, len(WIDE) * HARM, 16, 11)             # the groups of numbers, in order
WEIGHT = (1.0, .6, 1.3, .7, 1.1)
SIZE = sum(SIZES)
SURE = .8                                              # a guess has to be right this often on his own songs


def _bands(sr, n, edges):
    """Triangles over the frequencies of the transform, one per band."""
    f = np.fft.rfftfreq(n, 1 / sr)
    B = np.zeros((len(edges) - 2, len(f)))
    for i, (a, m, b) in enumerate(zip(edges, edges[1:], edges[2:])):
        B[i] = np.clip(np.minimum((f - a) / (m - a), (b - f) / (b - m)), 0, None)
    return B / np.maximum(B.sum(1, keepdims=True), 1e-9)


def _read(path, start, secs):
    import soundfile as sf
    try:
        with sf.SoundFile(path) as f:
            f.seek(int(start * f.samplerate))
            y = f.read(int(secs * f.samplerate), dtype="float32", always_2d=True).mean(1)
            if len(y):
                return y, f.samplerate
    except Exception:
        pass
    r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-ss", f"{start:.3f}", "-t", f"{secs:.3f}", "-i", path, "-vn", "-ac", "1", "-ar", "44100", "-f", "f32le", "-"],
                       capture_output=True, check=True, timeout=60).stdout
    return np.frombuffer(r, "<f4"), 44100


def hear(path: str, bpm: float, beat0: float, length: float) -> np.ndarray | None:
    """The song as numbers, from two stretches of eight bars where it is most likely in full swing."""
    bar = 240 / bpm
    secs = 2 * BARS * bar
    if length < secs + 8:
        return None
    parts = []
    for x in (.36, .66):
        t = beat0 + round((min(length * x, length - secs - 2) - beat0) / bar) * bar
        y, sr = _read(path, max(0, t - .05), secs + .2)
        if len(y) < sr * secs * .9:
            continue
        n, hop = (2048, 256) if sr > 30000 else (1024, 128)
        F = np.lib.stride_tricks.sliding_window_view(np.pad(y, n // 2), n)[::hop] * np.hanning(n)
        P = np.abs(np.fft.rfft(F.astype(np.float32), axis=1)) ** 2                       # the first transform
        fine = P @ _bands(sr, n, np.geomspace(35, min(16000, sr * .48), 26)).T
        top = fine.max() + 1e-12
        L = 10 * np.log10(np.maximum(fine / top, 1e-6))
        f = np.fft.rfftfreq(n, 1 / sr)
        W = np.stack([P[:, (f >= a) & (f < b)].sum(1) for a, b in WIDE], 1)
        W = np.log10(W / (W.max(0) + 1e-12) + 1e-3)
        up = np.maximum(0, np.diff(W, axis=0, prepend=W[:1]))                            # only what starts, not what rings on
        ft = np.arange(len(up)) * hop / sr - min(.05, t)
        run = np.concatenate([np.zeros((1, len(WIDE))), np.cumsum(up, 0)])
        g = np.arange(2 * BARS * STEPS + 1) * bar / STEPS - bar / STEPS / 2
        env = np.diff(np.stack([np.interp(g, ft + hop / sr / 2, run[1:, i]) for i in range(len(WIDE))], 1), axis=0)
        four = env.reshape(2, BARS * STEPS, len(WIDE))
        S = np.abs(np.fft.rfft(four, axis=1)).mean(0)                                    # the second transform
        rhythm = S[BARS * np.arange(1, HARM + 1)].T / (S[0][:, None] + 1e-6)
        kick = env[:, 0].reshape(-1, STEPS).mean(0).reshape(16, 3).sum(1)
        m = L.mean(0)
        parts.append(np.concatenate([m - m.mean(), L.std(0), rhythm.ravel(), kick / (kick.max() + 1e-6),
                                                             np.exp(-((bpm - np.arange(80, 185, 10)) / 7) ** 2)]))
    if not parts:
        return None
    v = np.mean(parts, 0)
    return v.astype(np.float32) if np.isfinite(v).all() and len(v) == SIZE else None


# ---------------------------------------------------------------------------- learning from his tags

def useful(g: str) -> bool:
    """Whether a genre tag says anything: "Dance" and "Other" don't."""
    return any(setlist.plain(x) not in BROAD for x in re.split(r"[;,/|]", g or ""))


def label(s) -> str:
    """The genre he gave it, in the app's words or his own; "" if there is none, or one that says nothing."""
    own = ""
    K = setlist.kinds(s)
    if s.own and s.genre:                              # his word counts whatever it is, "Dance" too
        return setlist.SAME.get(K[0], K[0].replace(" & ", " and "))
    for g in [*K, *(x.strip() for x in s.tags.split("|"))]:
        g = setlist.SAME.get(g, g.replace(" & ", " and "))
        if g in setlist.GENRES and g not in BROAD:
            return g
        if not own and g not in BROAD and g in K:
            own = g                                    # "Laiko", "Schlager": never guessed over
    return own


def parent(g: str) -> str:
    return "house" if g.endswith("house") or g == "house" else "techno" if g.endswith("techno") else "trance" if g.endswith("trance") else g


def scaled(X):
    m, d = X.mean(0), X.std(0) + 1e-3
    w = np.concatenate([np.full(n, k / np.sqrt(n)) for n, k in zip(SIZES, WEIGHT)])
    return lambda V: np.clip((V - m) / d, -4, 4) * w


def _fit(A, y, k):
    """Kernel ridge: every class against the rest, small classes count as much as big ones."""
    def K(a, b):
        d = np.maximum(0, (a ** 2).sum(1)[:, None] + (b ** 2).sum(1)[None] - 2 * a @ b.T)
        return np.exp(-d / 6)
    T = np.where(y[:, None] == np.arange(k), 1.0, 0.0)
    n = np.maximum(1, T.sum(0))
    W = (len(y) / k / n)[y]
    G = np.linalg.inv(K(A, A) + np.diag(.35 / W))
    C = G @ T
    f = lambda B: K(B, A) @ C
    f.blind = T - C / np.diag(G)[:, None]              # what it would say about each song without having learned it
    return f


def _bar(margin, right):
    """The smallest lead at which the guesses above it are right often enough; None if there is no such lead."""
    o = np.argsort(-margin)
    hit = np.cumsum(right[o]) / np.arange(1, len(o) + 1)
    ok = [i for i in range(min(7, len(o) - 1), len(o)) if hit[i] >= SURE]
    return (float(margin[o[ok[-1]]]), float(hit[ok[-1]]), (ok[-1] + 1) / len(o)) if ok else None


def _proof(margin, right, fold):
    """How often guesses are right, honestly: the lead asked for comes from four rounds, the score from the fifth.
    (share right, how many) or None when there is too little to say, or it isn't good enough."""
    hits = []
    for i in range(5):
        a, b = fold != i, fold == i
        cut = _bar(margin[a], right[a]) if a.sum() >= 8 else None
        if cut:
            hits += right[b][margin[b] >= cut[0]].tolist()
    n = len(hits)
    if n < 25:
        return None
    p, z = sum(hits) / n, 1.64
    low = (p + z * z / 2 / n - z * np.sqrt(p * (1 - p) / n + z * z / 4 / n / n)) / (1 + z * z / n)
    return (p, n) if low >= .7 else None


def learn(rows: list[tuple]) -> dict:
    """rows: (path, numbers, his genre or "", artist). Returns {"guess": {path: genre}, "from", "right", ...}."""
    count = {}
    for r in rows:
        count.setdefault(r[2], set()).add(r[0])
    names = sorted(g for g, L in count.items() if g and len(L) >= 5)
    known = [r for r in rows if r[2] in names]
    todo = [r for r in rows if not r[2]]
    out = {"guess": {}, "from": len(known), "names": names, "open": len(todo), "right": 0}
    if len(names) < 2 or len(known) < 16:
        return out
    if len(known) > 1500:                              # enough to learn from, and quick
        r = np.random.default_rng(2)
        pick, each = [], max(5, 1500 // len(names))
        for g in names:
            L = [x for x in known if x[2] == g]
            pick += [L[i] for i in r.permutation(len(L))[:each]]
        known = pick
    X = np.stack([r[1] for r in known])
    y = np.array([names.index(r[2]) for r in known])
    up = sorted({parent(g) for g in names})
    U = np.array([up.index(parent(g)) for g in names])
    # the check: five rounds, each time without a fifth of the artists
    who = [setlist.plain(r[3]) or r[0] for r in known]
    folds = {a: i % 5 for i, a in enumerate(np.random.default_rng(1).permutation(sorted(set(who))))}
    f = np.array([folds[a] for a in who])
    O = np.zeros((len(known), len(names)))
    for i in range(5):
        a, b = f != i, f == i
        if b.any() and a.sum() >= 8:
            z = scaled(X[a])
            O[b] = _fit(z(X[a]), y[a], len(names))(z(X[b]))

    def tell(M):
        """Winner and lead, for the exact genre and for its family (house, techno, trance)."""
        s = np.sort(M, 1)
        G = np.stack([M[:, U == j].max(1) for j in range(len(up))], 1)
        t = np.sort(G, 1)
        return M.argmax(1), s[:, -1] - s[:, -2], G.argmax(1), (t[:, -1] - t[:, -2] if len(up) > 1 else np.zeros(len(M)))
    a, am, b, bm = tell(O)
    p1, p2 = _proof(am, a == y, f), _proof(bm, b == U[y], f) if len(up) > 1 else None
    one, fam = _bar(am, a == y) if p1 else None, _bar(bm, b == U[y]) if p2 else None
    out["right"] = round(float((a == y).mean()), 3)
    if not todo or not (one or fam):
        return out
    z = scaled(X)
    a, am, b, bm = tell(_fit(z(X), y, len(names))(z(np.stack([r[1] for r in todo]))))
    for i, r in enumerate(todo):
        if one and am[i] >= one[0]:
            out["guess"][r[0]] = names[a[i]]
        elif fam and bm[i] >= fam[0]:
            out["guess"][r[0]] = up[b[i]]
    out["sure"] = round(min(p[0] for c, p in ((one, p1), (fam, p2)) if c), 3)
    return out


# ---------------------------------------------------------------------------- listening in the background

class Ear:
    """Listens to one song after another while the set window is in use. About a second each, once per song."""

    def __init__(self):
        self.lock, self.thread = threading.Lock(), None
        self.file, self.mem, self.bad = None, {}, set()
        self.done = self.total = 0
        self.learned, self.key, self.at, self.school = {"guess": {}}, None, 0, threading.Lock()

    def open(self, file, load):
        with self.lock:
            if self.file != file:
                d, mem = load(file, {}), {}
                for p, x in d.items() if isinstance(d, dict) else ():
                    try:
                        v = np.frombuffer(base64.b64decode(x[1]), "<f2").astype(np.float32)
                        if len(v) == SIZE and np.isfinite(v).all():
                            mem[p] = (float(x[0]), v)
                    except (TypeError, ValueError, KeyError, IndexError):
                        continue                               # heard again, that is all
                self.mem, self.key, self.at, self.learned, self.file = mem, None, 0, {"guess": {}}, file

    @staticmethod
    def stamp(p):
        st = os.stat(p)
        if getattr(st, "st_blocks", 1) == 0:
            raise OSError("still in the cloud")                    # reading it would download it
        return round(st.st_mtime, 1)

    def start(self, songs, dump, busy=lambda: False):
        with self.lock:
            if self.thread and self.thread.is_alive():
                return
            todo = []
            for s in songs:
                try:
                    k = self.stamp(s.path)
                except OSError:
                    continue
                if s.bpm and (s.path, k) not in self.bad and (self.mem.get(s.path) or (None,))[0] != k:
                    todo.append((s, k))
            here = {s.path for s in songs}                     # a song that is gone for good; not one on a drive that isn't plugged in
            for p in [p for p in self.mem if p not in here and os.path.isdir(os.path.dirname(p)) and not os.path.exists(p)]:
                del self.mem[p]
            self.total, self.done = len(todo), 0
            if todo:
                self.thread = threading.Thread(target=self._run, args=(todo, dump, busy), daemon=True)
                self.thread.start()

    def _run(self, todo, dump, busy):
        last = time.time()
        for s, k in todo:
            while busy():
                time.sleep(2)
            try:
                v = hear(s.path, s.bpm, s.beat0 or 0.0, s.length)
            except Exception:
                v = None
            with self.lock:
                if v is None:
                    self.bad.add((s.path, k))
                else:
                    self.mem[s.path] = (k, v)
                self.done += 1
            if time.time() - last > 15 or self.done == self.total:
                self.save(dump)
                last = time.time()
            time.sleep(.01)

    def save(self, dump):
        with self.lock:
            d = {p: [k, base64.b64encode(v.astype("<f2").tobytes()).decode()] for p, (k, v) in self.mem.items()}
        try:
            dump(d, self.file)
        except OSError:
            pass

    def busy(self):
        return bool(self.thread and self.thread.is_alive())

    def study(self, songs) -> dict:
        """What his tags teach, for the songs heard so far. Again only when something changed."""
        with self.school:
            return self._study(songs)

    def _study(self, songs) -> dict:
        with self.lock:
            have = {p: v for p, (_, v) in self.mem.items()}
        rows = [(s.path, have[s.path], label(s), s.artist) for s in songs if s.path in have]
        key = hash(tuple((r[0], r[2]) for r in rows))
        if key != self.key and (not self.busy() or len(rows) >= max(24, self.at * 1.25)):
            got = learn(rows)
            self.key, self.at = key, len(rows)
            self.learned = got
        return self.learned

    def plan(self, songs, mine: dict) -> tuple[list, dict]:
        """(the order to sort them in, {path: the genre it sounds like}). The most different songs come first, so that a
        handful covers the whole library. A hint is only a hint: nothing is filed without him."""
        with self.lock:
            have = {s.path: self.mem[s.path][1] for s in songs if s.path in self.mem}
        P, todo = list(have), [s.path for s in songs if s.path not in mine]
        if len(P) < 3:
            return todo + [s.path for s in songs if s.path in mine], {}
        X = np.stack([have[p] for p in P])
        Z = scaled(X)(X)
        known = [i for i, p in enumerate(P) if p in mine]
        d = np.full(len(P), 1e9)
        for i in known:
            d = np.minimum(d, ((Z - Z[i]) ** 2).sum(1))
        if not known:
            d = -((Z - np.median(Z, 0)) ** 2).sum(1)                  # start with the most typical one
        order, left = [], {i for i, p in enumerate(P) if p not in mine}
        while left and len(order) < 60:
            i = max(left, key=lambda i: d[i])
            order.append(P[i])
            left.discard(i)
            e = ((Z - Z[i]) ** 2).sum(1)
            d = e if len(order) == 1 and not known else np.minimum(d, e)
        seen = set(order)
        order += [p for p in todo if p not in seen] + [s.path for s in songs if s.path in mine]
        names = sorted({mine[P[i]] for i in known if sum(mine[P[j]] == mine[P[i]] for j in known) >= 2})
        K = [i for i in known if mine[P[i]] in names]
        if len(names) < 2 or len(K) < 6:
            return order, {}
        y = np.array([names.index(mine[P[i]]) for i in K])
        f = _fit(Z[K], y, len(names))
        right = float((f.blind.argmax(1) == y).mean())
        if right < max(.6, np.bincount(y).max() / len(y) + .1 * (np.bincount(y).max() / len(y) < .85)):
            return order, {}                                        # no better than saying the commonest one each time
        M = f(Z)
        return order, {p: names[M[i].argmax()] for i, p in enumerate(P) if p not in mine}

    def near(self, path: str, songs) -> list[tuple]:
        """The other songs, the most alike first: [(distance, path)]"""
        with self.lock:
            have = {s.path: self.mem[s.path][1] for s in songs if s.path in self.mem}
        if path not in have or len(have) < 3:
            return []
        P = list(have)
        z = scaled(np.stack([have[p] for p in P]))
        D = np.sqrt(((z(np.stack([have[p] for p in P])) - z(have[path][None])) ** 2).sum(1))
        return sorted((float(d), p) for d, p in zip(D, P) if p != path)


EAR = Ear()
