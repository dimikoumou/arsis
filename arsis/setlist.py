"""Sets: a sentence in, a playlist out. Picks and orders songs from his own library, on this Mac, by rules.

read()    what the sentence asks for (length, genres, tempo, how the energy moves, songs he names)
build()   the songs in order: a beam search over energy, key, tempo, genre and variety
check()   times, energy and the hand-over from each song to the next, for any order of songs
others()  what else would fit in one place

What it could not use of the sentence is said, never guessed at."""
from __future__ import annotations

import difflib
import math
import re
import unicodedata
from dataclasses import dataclass, field

import numpy as np

from .key import camelot_of

NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
       "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "forty five": 45, "fifty": 50, "sixty": 60,
       "ninety": 90, "half a": .5, "half an": .5, "an": 1, "a": 1}

# how people write a genre -> what to look for in tags, folders and playlist names
SAME = {"dnb": "drum and bass", "d&b": "drum and bass", "d and b": "drum and bass", "drum n bass": "drum and bass",
        "drum & bass": "drum and bass", "drum and base": "drum and bass", "drum & base": "drum and bass", "jungle": "jungle",
        "hiphop": "hip hop", "hip-hop": "hip hop", "rap": "hip hop", "rnb": "r&b", "r and b": "r&b", "ukg": "uk garage",
        "prog house": "progressive house", "prog": "progressive house", "tech-house": "tech house", "deephouse": "deep house",
        "techhouse": "tech house", "afrohouse": "afro house", "psytrance": "psy trance", "psy-trance": "psy trance",
        "nu-disco": "nu disco", "reggaetón": "reggaeton", "electronic": "electronic", "bigroom": "big room"}
GENRES = ["tech house", "deep house", "afro house", "progressive house", "electro house", "bass house", "melodic house",
          "melodic techno", "hard techno", "minimal techno", "big room", "future house", "slap house", "tropical house",
          "uk garage", "speed garage", "drum and bass", "liquid", "neurofunk", "psy trance", "hard trance", "nu disco",
          "house", "techno", "trance", "garage", "jungle", "dubstep", "trap", "hip hop", "r&b", "pop", "disco", "funk", "soul",
          "edm", "electro", "eurodance", "hardstyle", "hardcore", "breaks", "breakbeat", "ambient", "downtempo", "minimal",
          "acid", "reggaeton", "latin", "dancehall", "reggae", "afrobeats", "amapiano", "baile funk", "rock", "indie",
          "electronic", "dance", "bass", "mashups", "remixes"]
LIFT = {"deep house": -.12, "ambient": -.4, "downtempo": -.35, "liquid": -.1, "melodic house": -.08, "disco": -.04,
        "nu disco": -.06, "tropical house": -.12, "hard techno": .14, "hardstyle": .18, "hardcore": .2, "big room": .1,
        "techno": .05, "drum and bass": .05, "neurofunk": .12, "bass house": .08, "electro house": .07}

# the shape of a night, in energy from 0 to 1. The first match counts
PLACES = [(r"warm ?-?up|opening (?:set|slot|for)|opener set", "Warm-up", [.25, .4, .55]),
          (r"peak ?-?time|main ?stage|festival|headlin\w*", "Peak time", [.7, .85, .97, .9]),
          (r"after ?-?(?:hours|party)|closing (?:set|slot)", "After hours", [.75, .6, .5, .4]),
          (r"dinner|restaurant|caf[eé]|brunch|cocktails?|background", "Background", [.12, .2, .25, .2]),
          (r"lounge|bar\b|sunset|beach|pool ?-?(?:party|side)?|rooftop|terrace|picnic|bbq|barbecue", "Easy-going", [.25, .4, .55, .5]),
          (r"wedding|birthday|prom\b|school dance|house ?party|party|frat", "Party", [.45, .65, .9, .95, .8]),
          (r"club|warehouse|rave|night ?club|boiler ?room", "Club night", [.5, .7, .95, .85]),
          (r"gym|work ?-?out|running", "Workout", [.65, .85, .95, .7])]
LOW, MID, HIGH = .2, .55, .95
WORDS = [(r"very chill|super chill|really chill|ambient|calm|quiet|sleepy", .12), (r"chill(?:ed|er|ing)?|mellow|relax(?:ed|ing)?|soft|slow|easy|laid ?-?back|smooth|low(?:-| )?(?:energy|key)?|deep|gentle|warm", LOW),
         (r"groovy|groove|normal|medium|middle|mid(?:-| )energy|steady|bouncy", MID), (r"hyped?|high(?:-| )?(?:energy)?|hard|peak|bang(?:ers?|ing)|intense|energetic|loud|heavy|big|crazy|wild|full(?:-| )?(?:energy|on)?|massive", HIGH)]
LEVEL = "|".join(f"(?:{w})" for w, _ in WORDS)
STOP = set("""a about after all along also always am an and any are as at back be because been before below best between bit both bpm but by can choose could create crowd
dance decent do does dj doing down each electronic end ending energy every everyone few feel feeling finish fits for from fun get getting give go goes going gonna good got great have having hear hour hours how i id if im in into
is it its just keep kind know later length let lets library like list little long lot lots made make makes making maybe me min mins minute minutes mix mixed mixes mixing more most mostly much music must my need nice night no nothing
now of off ok okay on once one only opening or other our out over overall people play playing playlist please plus pretty put quick really requested same set sets should small so some something song songs sound sounds start starting starts still stuff
such take tempo than that the their them then there these they thing things think this those through till time to tonight too track tracks tunes until up us use using vibe vibes want wanna was way we well were what when where which while who
will with would you your bring build builds building ease raise rise rises rising drop drops towards toward around roughly ish near under above least max minimum maximum lasting last lasts first middle half hr hrs h m part whole kinda sort type style songs' not dont don't never without except skip avoid exclude include including featuring plays open opens close closes closing slowly gradually gets friday saturday sunday monday tuesday wednesday thursday weekend tomorrow evening day
im playing at for venue gig event my friends friend ends goes then""".split())


LETTERS = str.maketrans({"ø": "o", "ł": "l", "đ": "d", "ı": "i", "æ": "ae", "œ": "oe", "ß": "ss", "’": "'", "ς": "σ"})


def plain(s: str) -> str:
    """Small letters without accents, in any script."""
    s = "".join(c for c in unicodedata.normalize("NFKD", str(s or "").lower().translate(LETTERS)) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^\w&'.: -]+|_", " ", s)).strip()


def base_title(t: str) -> str:
    """The song itself, whatever the version: no two versions of one song in a set."""
    t = re.sub(r"[\(\[].*?[\)\]]", " ", str(t or "").lower())
    t = re.sub(r"\b(extended|original|radio|club|vip|remix|mix|edit|remaster(?:ed)?|feat|ft)\b.*$", " ", t)
    return re.sub(r"[^a-z0-9]+", " ", t).strip() or plain(t)


# ---------------------------------------------------------------------------- a song, as this module sees it

@dataclass
class Song:
    path: str
    title: str
    artist: str = ""
    bpm: float = 0.0
    key: str = ""                 # "8A" or ""
    length: float = 0.0
    tags: str = ""                # genre tag, folder and playlists, plain text
    genre: str = ""
    energy: float = .5
    heard: bool = False           # listened to by the app (its parts are known)
    parts: list = field(default_factory=list)       # [{"label","start","end","bars","intensity"}]
    pads: dict = field(default_factory=dict)        # {"Intro": 0, "Drop 1": 3, ...}: cue name -> pad
    times: dict = field(default_factory=dict)       # the same names -> seconds
    vocals: list = field(default_factory=list)      # [(start s, end s)]
    stars: int = 0
    plays: int | None = None
    year: int = 0
    added: str = ""
    lists: list = field(default_factory=list)       # his playlists it is in
    own: bool = False             # the genre is his own word
    filed: str = ""               # the playlist its genre puts it in
    tag: str = ""                 # what rekordbox says the genre is, trusted or not
    ear: str = ""                 # the genre the app heard, for a song without one
    beat0: float | None = None    # a downbeat: mixes start exactly on the grid


def camelot(k: str) -> str:
    k = (k or "").strip()
    m = re.fullmatch(r"0?(\d{1,2})\s*([ABab])", k)
    if m and 1 <= int(m[1]) <= 12:
        return f"{int(m[1])}{m[2].upper()}"
    m = re.fullmatch(r"0?(\d{1,2})\s*([dmDM])", k)          # Open Key: 1d = 8B, 1m = 8A
    if m and 1 <= int(m[1]) <= 12:
        return f"{(int(m[1]) + 6) % 12 + 1}{'B' if m[2] in 'dD' else 'A'}"
    try:
        return camelot_of(k) or ""
    except Exception:
        return ""


def key_cost(a: str, b: str) -> float:
    """0: the same key. Up to .15: fits. Over .5: clashes. Unknown: in the middle."""
    if not a or not b:
        return .35
    na, nb = int(a[:-1]), int(b[:-1])
    d = min((na - nb) % 12, (nb - na) % 12)
    if a[-1] == b[-1]:
        return (0, .08, .4, .7, .85, 1, 1)[d]
    return (.1, .4, .75, .9, 1, 1, 1)[d]


def key_word(a: str, b: str) -> str:
    c = key_cost(a, b)
    return "" if not a or not b else "same key" if c == 0 else "keys fit" if c <= .15 else "keys are a stretch" if c <= .45 else "keys clash"


def tempo_step(a: float, b: float) -> tuple[float, float]:
    """How far b has to be pushed to sit on a, in percent, and the factor (half or double time counts as the same)."""
    if not a or not b:
        return 0.0, 1.0
    f = min((1.0, .5, 2.0), key=lambda k: abs(math.log2(b * k / a)))
    return (a / (b * f) - 1) * 100, f


def energies(rows: list[dict], stars: bool = False) -> list[float]:
    """0..1 against the rest of his library, from what was heard (how dense the loud parts are, how much of the song
    has the beat), the tempo and the genre. A song not heard yet goes by tempo and genre only."""
    n = len(rows)
    if not n:
        return []

    def rank(v):
        v = np.array([np.nan if x is None else x for x in v], float)
        ok, out = ~np.isnan(v), np.full(n, np.nan)
        if ok.sum() == 1:
            out[ok] = .5
        elif ok.any():
            s = np.sort(v[ok])
            out[ok] = [(np.searchsorted(s, x, "left") + np.searchsorted(s, x, "right") - 1) / 2 / (len(s) - 1) for x in v[ok]]
        return out
    bpm = np.array([r.get("bpm") or 0 for r in rows], float)
    # tempo counts by itself (100 easy, 140 hard) and against the library
    t = .5 * np.clip((bpm - 96) / 50, 0, 1) + .5 * np.nan_to_num(rank([b or None for b in bpm]), nan=.5)
    d, k = rank([r.get("dense") for r in rows]), rank([r.get("beat") for r in rows])
    e = np.where(np.isnan(d), t, .45 * np.nan_to_num(d, nan=.5) + .2 * np.nan_to_num(k, nan=.5) + .35 * t)
    e = e + np.array([lift(r.get("tags", "")) for r in rows])
    lo, hi = np.percentile(e, 3), np.percentile(e, 97)
    e = np.clip((e - lo) / (hi - lo), 0, 1) * .94 + .03 if hi - lo > .05 else np.full(n, .5)
    if stars:
        s = np.array([r.get("stars") or 0 for r in rows], float)
        e = np.where(s > 0, .06 + (s - 1) * .22, e)
    return [round(float(x), 3) for x in e]


def lift(tags: str) -> float:
    return next((v for k, v in sorted(LIFT.items(), key=lambda x: -len(x[0])) if re.search(rf"\b{re.escape(k)}\b", tags)), 0.0)


# ---------------------------------------------------------------------------- the sentence

@dataclass
class Wish:
    minutes: float = 60.0
    count: int = 0
    curve: list = field(default_factory=lambda: [.4, .65, .9, .8])
    shape: str = ""
    genres: list = field(default_factory=list)      # the main ones, in the order he said them
    side: list = field(default_factory=list)        # "a bit of ..."
    no: list = field(default_factory=list)
    phases: bool = False                            # one genre after the other
    bpm: tuple | None = None                        # (low, high): nothing outside
    bpm_line: tuple | None = None                   # (start, end)
    first: str = ""
    last: str = ""
    must: list = field(default_factory=list)
    skip: list = field(default_factory=list)        # paths
    short: bool = False                             # quick mixes: out after the first drop
    strict: bool = False                            # keys must fit
    unplayed: bool = False
    stars: int = 0
    years: tuple | None = None
    recent: bool = False
    said: list = field(default_factory=list)        # what was understood, in words
    unused: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    pool: list = field(default_factory=list)        # the songs that may be used
    scale: dict = field(default_factory=dict)       # path -> energy among those songs


def wish(text: str, songs: list[Song]) -> Wish:
    """The sentence, and which of his songs it leaves. Energy counts half against those songs alone: the hardest hip
    hop song is the peak of a hip hop night, even next to a library full of techno."""
    return _scaled(read(text, songs), songs, songs)


def line(c) -> list[float] | None:
    """An energy line he drew: 2 to 32 heights from 0 to 1."""
    if not isinstance(c, list) or not 2 <= len(c) <= 32 or any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in c):
        return None
    return [round(min(1.0, max(0.0, float(x))), 3) for x in c]


SHAPES = {"build": ("Builds up, then eases off", [.4, .65, .9, .8]), "rise": ("Chill to high energy", [.2, .54, .95]), "peak": ("High energy all the way", [.88, .95, .92]),
          "chill": ("Chill all the way", [.12, .2, .25, .2]), "warm": ("Warm-up", [.25, .4, .55]), "waves": ("Up and down in waves", [.45, .85, .5, .92, .55, .9]),
          "down": ("High energy to chill", [.92, .65, .2])}


def picked(d: dict, songs: list[Song], near=None) -> Wish:
    """The same from the drop-downs instead of a sentence. near: his songs by how much they sound like the one he chose."""
    w = Wish()
    by = {s.path: s for s in songs}
    txt = lambda k: [str(x) for x in d.get(k) or [] if isinstance(x, str)][:200]
    num = lambda x, lo, hi: min(hi, max(lo, float(x)))
    w.count = int(num(d.get("count") or 0, 0, 300))
    w.minutes = num(d.get("minutes") or 60, 10, 900)
    w.shape, w.curve = SHAPES.get(d.get("shape"), SHAPES["build"])
    if own := line(d.get("curve")):
        w.shape, w.curve = str(d.get("shapeName") or "")[:40] or "Your own energy", own
    w.genres = [tagid(g) for g in txt("genres")]
    w.phases = bool(d.get("turns")) and len(w.genres) > 1
    w.must = [p for p in txt("songs") if p in by]
    L = songs
    lists, artists = set(txt("lists")), {plain(a) for a in txt("artists")}
    keep = set(w.must)
    if lists:
        L = [s for s in L if lists & set(s.lists) or s.path in keep]
    if artists:
        L = [s for s in L if artists & set(names_of(s.artist)) or s.path in keep]
    if d.get("bpm"):
        lo, hi = sorted(num(x, 40, 220) for x in d["bpm"][:2])
        L = [s for s in L if lo - .5 <= s.bpm <= hi + .5 or s.path in keep]
    if w.genres:
        L = [s for s in L if any(_has(s.tags, g) for g in w.genres) or s.path in keep]
    like = by.get(str(d.get("like") or ""))
    if like:
        if near:
            need = w.count or max(3, round(w.minutes / 4.5))
            inside = {s.path for s in L}
            far = {p: i for i, p in enumerate(p for _, p in near if p in inside)}
            L = [s for s in L if far.get(s.path, 1e9) < max(need * 2, 12) or s.path in keep or s is like]
        else:
            w.notes.append(f"I haven’t listened to {like.title} yet, so I couldn’t look for songs like it.")
    w.said = [f"{w.count} songs" if w.count else clock_words(w.minutes), *([(" then " if w.phases else ", ").join(map(_name, w.genres))] if w.genres else
              [", ".join(txt("artists")[:2])] if artists else txt("lists")[:1]), w.shape]
    return _scaled(w, L, songs, ready=True)


def names_of(artist: str) -> list[str]:
    """"A, B feat. C" counts for each of them, and as a whole."""
    whole = plain(artist)
    return [x for x in dict.fromkeys([whole, *(plain(x) for x in re.split(r"\s*(?:,|;|/|\bfeat\.?|\bft\.?|\bfeaturing\b|\bvs\.?|\bx\b(?= )|&|\band\b)\s*", artist or "", flags=re.I))]) if x]


def _scaled(w: Wish, L: list[Song], songs: list[Song], ready: bool = False) -> Wish:
    w.pool = [s for s in L if s.bpm] if ready else pool(w, songs)
    if len(w.pool) >= 6:
        v = np.array([s.energy for s in w.pool])
        o = np.sort(v)
        rank = (np.searchsorted(o, v, "left") + np.searchsorted(o, v, "right") - 1) / 2 / (len(v) - 1)
        w.scale = {s.path: round(float(.5 * a + .5 * (.03 + .94 * b)), 3) for s, a, b in zip(w.pool, v, rank)}
    return w


def _en(w: Wish, s: Song) -> float:
    return w.scale.get(s.path, s.energy)


def _num(s: str) -> float:
    s = s.strip()
    return float(NUM[s]) if s in NUM else float(s.replace(",", "."))


_N = r"(\d+(?:[.,]\d+)?|" + "|".join(sorted(NUM, key=len, reverse=True)) + ")"


# other ways to say the same, made plain before anything is read
SAY = [(r"\bnew years?(?: eve)?\b|\bnye\b", "party"), (r"\bminimal (?=talking|vocals?|breaks?\b)", ""),
       (r"\b(?:nothing|not|dont go|never|no) (?:above|over|faster than|higher than|more than|past)(?= \d)", "under"),
       (r"\b(?:nothing|not|dont go|never|no) (?:below|under|slower than|lower than|less than)(?= \d)", "over"),
       (r"\b(?:anything|everything|all) (?:but|except)\b|\b(?:i )?(?:hate|dislike)\b|\b(?:dont|do not|please dont) (?:play|want|like|use|need|put)(?: me)?(?: any| too much)?\b|\bnot (?:much|too much|any|into|so much)\b|\bless\b|\bstay away from\b|\bleave out\b|\bminus\b|\bzero\b|\bnothing(?= [a-z])", "no"),
       (r"\b(?:a |the )?(?:couple|pair)(?: of)? hours\b", "2 hours"), (r"\b(?:a )?few hours\b", "3 hours"),
       (r"\b(?:an? )?hour (?:and a|n a|and) half\b|\b1 hour (?:and a )?half\b", "90 minutes"), (r"\bhalf(?: an| a)? hour\b", "30 minutes"),
       (r"\bthree quarters of an hour\b", "45 minutes"), (r"\bminuts?\b|\bminuets?\b|\bmintues?\b", "minutes"), (r"\b(\d{2,3})m\b", r"\1 minutes"),
       (r"\btil\b|\btill\b|\buntil\b", "to")]


def _spell(t: str, known: set) -> str:
    """Small slips in the words that matter: "tech hosue", "minuets"."""
    good = sorted({x for g in [*GENRES, *SAME] for x in g.split() if len(x) > 3 and x.isalpha()} | {"minutes", "hours", "start", "chill", "songs", "energy"})
    sure = set(good) | STOP | known | {"trance", "teach", "horse", "trick", "mouse", "breath", "funky", "popular"}

    def one(m):
        x = m[0]
        if len(x) < 4 or x in sure or re.fullmatch(LEVEL, x):
            return x
        c = [g for g in difflib.get_close_matches(x, good, 3, .75 if len(x) < 6 else .8) if g[0] == x[0]]
        return c[0] if c else x
    return re.sub(r"[a-z]+", one, t)


def _clock(t: str):
    """"10pm to 1am", "22:00-01:00", "9 to midnight", "11-2": minutes, and the place in the sentence."""
    H = r"(\d{1,2})(?:[:.](\d\d))? ?(am|pm)?|(midnight|noon)"
    for m in re.finditer(rf"\b(?:from )?(?:{H}) ?(?:-|to) ?(?:{H})\b(?! ?(?:hours?|hrs?|h\b|min|songs|tracks|bpm|stars?|\d|am|pm))", t):
        a, am, ap, aw, b, bm, bp, bw = m.groups()
        if (a and int(a) > 24) or (b and int(b) > 24) or (am and int(am) > 59) or (bm and int(bm) > 59):
            continue
        said = ap or bp or aw or bw or am or bm
        if not said and (int(a) > 12 or int(b) > 12 or int(a) < 6 or int(b) > 7):      # "2-3" could be anything; "11-2" is a night
            continue

        def mins(h, mm, p, word):
            if word:
                return 0 if word == "midnight" else 720
            h = int(h) % 12 + 12 if p == "pm" else int(h) % 12 if p == "am" else int(h)
            return h * 60 + int(mm or 0)
        x, y = mins(a, am, ap, aw), mins(b, bm, bp, bw)
        vague = (a and not ap and int(a) <= 12 and not am) or (b and not bp and int(b) <= 12 and not bm)
        d = (y - x) % 720 if vague else (y - x) % 1440
        if 20 <= d <= 900 or d == 0 and vague:
            return d or 720, m.span()
    return None


def read(text: str, songs: list[Song]) -> Wish:
    w = Wish()
    text = re.sub(r"(\d) ?\+", r"\1 plus", text)
    text = re.sub(r"\b(not (?:too|so|very|that) \w+)\s*,", r"\1 stuff,", text, flags=re.I)
    t = " " + plain(re.sub("[–—→>]+", "-", text).replace("->", "-")).replace("'", "") + " "
    for rx, to in SAY:
        t = re.sub(rx, to, t)
    t = _spell(t, {x for s in songs for x in re.findall(r"[a-z]+", plain(s.title) + " " + plain(s.artist))})
    raw = t

    def cut(rx, fn=None, count=0):
        """Take what matches out of the sentence, so that nothing is read twice."""
        nonlocal t
        hit = list(re.finditer(rx, t))
        if count:
            hit = hit[:count]
        for m in hit:
            if fn:
                fn(m)
        for m in reversed(hit):
            t = t[:m.start()] + " " * (m.end() - m.start()) + t[m.end():]
        return hit

    # --- songs and artists he names. Only after a word that says so, or in quotes: a song can be called "House"
    names: dict[str, list] = {}
    for s in songs:
        for n in {plain(s.title), base_title(s.title)}:
            if len(n) >= 3:
                names.setdefault(n, []).append((s.path, "song"))
        for a in re.split(r",|&| x | feat\.? | ft\.? | and ", " " + plain(s.artist) + " "):
            if len(a.strip()) >= 3:
                names.setdefault(a.strip(), []).append((s.path, "artist"))
    order = sorted(names, key=len, reverse=True)
    ask = [("first", r"(?:first (?:song|track|one)(?: is| should be)?|start(?:s|ing)?(?: off)?|open(?:s|ing)?|begin(?:ning)?|kick(?:ing)? off) with"),
           ("last", r"(?:last (?:song|track|one)(?: is| should be)?|(?:end(?:s|ing)?|clos(?:e|es|ing)|finish(?:es|ing)?) (?:with|on))"),
           ("skip", r"(?:no|without|skip|not|except|avoid|exclude|leave out|nothing by|dont play|do not play)"),
           ("must", r"(?:with|include|including|must have|has to have|featuring|play|add|plus|and also|some|lots of|and|by)")]
    genre_words = set(GENRES) | set(SAME)
    for what, rx in ask:
        for m in list(re.finditer(rf"\b{rx} (?:the song |the track |songs by |tracks by |anything by |something by |some |by )?\"?", t)):
            rest = t[m.end():]
            n = next((n for n in order if re.match(rf"{re.escape(n)}\b", rest)), None)
            if not n or n in genre_words and not raw[m.end() - 1:m.end()] == '"':
                continue
            if what == "must" and (n in STOP or re.fullmatch(LEVEL, n)):
                continue
            hits = names[n]
            path = [p for p, k in hits if k == "song"] or [p for p, _ in hits]
            title = next(s.title if any(k == "song" for _, k in hits) else n.title() for s in songs if s.path == path[0])
            if what == "first":
                w.first = path[0]
                w.said.append(f"Opens with {title}")
            elif what == "last":
                w.last = path[0]
                w.said.append(f"Ends with {title}")
            elif what == "skip":
                w.skip += [p for p, _ in hits]
                w.said.append(f"No {title}")
            else:
                w.must += path[:1] if any(k == "song" for _, k in hits) else path[:2]
                w.said.append(f"With {title}")
            a, b = m.start(), m.end() + len(n)
            t = t[:a] + " " * (b - a) + t[b:]

    # a name on its own also counts, if it can't be anything else
    for n in order:
        m = re.search(rf"\b{re.escape(n)}\b", t)
        if not m or n in genre_words or n in STOP or re.fullmatch(LEVEL, n) or len(n) < 5 or any(re.search(rf"\b(?:{rx})", n) for rx, _, _ in PLACES):
            continue
        song = any(k == "song" for _, k in names[n])
        if song and " " not in n and not re.match(r" (?:first|last)\b", t[m.end():]):
            continue                                  # one-word titles are too often just words
        path, title = [p for p, _ in names[n]], next(s.title if song else n.title() for s in songs if s.path == names[n][0][0])
        if song and re.match(r" first\b", t[m.end():]):
            w.first = path[0]
            w.said.append(f"Opens with {title}")
        elif song and re.match(r" last\b", t[m.end():]):
            w.last = path[0]
            w.said.append(f"Ends with {title}")
        else:
            w.must += path[:1] if song else path[:2]
            w.said.append(f"With {title}")
        t = t[:m.start()] + " " * (m.end() - m.start()) + t[m.end():]

    # --- how long
    got = [0.0]
    if c := _clock(t):
        got[0] = c[0]
        t = t[:c[1][0]] + " " * (c[1][1] - c[1][0]) + t[c[1][1]:]
    turns = [n for n, rx in ((2, "second|2nd"), (3, "third|3rd"), (4, "fourth|4th")) if re.search(rf"\b(?:{rx}) hour\b", t)]
    if turns and re.search(r"\bfirst hour\b", t):       # "first hour deep house, second hour tech house"
        got[0] = got[0] or 60 * max(turns)
        cut(r"\b(?:the )?(?:second|third|fourth|2nd|3rd|4th) hour(?: of| is)?\b", lambda m: None)
        w.phases = True
    cut(r"\b(?:the )?(?:first|last) (?:hour|half)(?: of| is)?\b")

    def hours(m):
        got[0] += _num(m[1]) * 60 + (30 if m[2] else 0) + (_num(m[3]) if m[3] else 0)
    cut(rf"\b{_N} and a half ?(?:hours?|hrs?|h)\b", lambda m: got.__setitem__(0, got[0] + _num(m[1]) * 60 + 30))
    if not got[0] and not cut(r"\b(?:for )?(\d):(\d\d)(?: ?(?:h|hours?))?\b(?! ?(?:am|pm))", lambda m: got.__setitem__(0, int(m[1]) * 60 + int(m[2])), 1):
        cut(rf"\b{_N}[ -]?(?:hours?|hrs?|h)(?=\d|\b)( and a half)?(?: ?(?:and )?(\d\d?|fifteen|twenty|thirty|forty five|forty|ten) ?(?:min(?:ute)?s?|m)?\b(?! ?(?:songs|tracks|bpm)))?", hours)
        cut(rf"\b{_N}[ -]?(?:minutes?|mins?)\b", lambda m: got.__setitem__(0, got[0] + _num(m[1])))
    if got[0]:
        w.minutes = min(720.0, max(5.0, got[0]))
    cut(rf"\b(?:about |around )?{_N} (?:good |great |of my )?(?:songs|tracks|tunes|bangers|records)\b", lambda m: setattr(w, "count", int(max(2, min(200, _num(m[1]))))), 1)
    w.said.insert(0, f"{w.count} songs" if w.count and not got[0] else clock_words(w.minutes) + ("" if got[0] else " (you didn’t say how long)"))

    # --- how fast
    def rng(m):
        a, b = sorted((float(m[1]), float(m[2])))
        w.bpm = (a, b)
        w.said.append(f"{a:g} to {b:g} BPM")

    def line(m):
        w.bpm_line = (float(m[1]), float(m[2]))
        w.said.append(f"From {m[1]} up to {m[2]} BPM" if float(m[2]) > float(m[1]) else f"From {m[1]} down to {m[2]} BPM")
    B = r"((?:[6-9]\d|1\d\d|200)(?:\.\d+)?)"             # 60 to 200, so it can only be a tempo
    NO = r"(?! ?(?:hours?|hrs?|min|songs|tracks|tunes|bangers|s\b|people|\d|%))"
    t = re.sub(r"\bbpm (?=\d)", " ", t)
    t = re.sub(rf"(?<=\d) ?bpm(?= ?(?:-|to|and) ?{B})", "", t)
    cut(rf"\b(?:start(?:ing|s)?|begin(?:ning)?)?(?: at| from| around)? ?{B} ?(?:bpm)? (?:and )?(?:then )?(?:end(?:ing|s)?|finish(?:ing)?|up|going|go|build(?:ing)?|rising|climb(?:ing)?) (?:up )?(?:at|to|around|on|with)? ?{B}{NO}(?: ?bpm)?\b", line, 1)
    cut(rf"\bfrom {B} to {B}{NO}(?: ?bpm)?\b", line, 1)
    cut(rf"\b(?:between )?{B} ?(?:-|to|and) ?{B}{NO}(?: ?bpm)?\b", rng, 1)
    cut(rf"\b(?:under|below|max(?:imum)?|at most|no faster than|slower than) {B}{NO} ?(?:bpm)?\b", lambda m: (setattr(w, "bpm", ((w.bpm or (0, 0))[0], float(m[1]))), w.said.append(f"Under {m[1]} BPM")), 1)
    cut(rf"\b(?:over|above|min(?:imum)?|at least|faster than) {B}{NO} ?(?:bpm)?\b", lambda m: (setattr(w, "bpm", (float(m[1]), (w.bpm or (0, 999))[1])), w.said.append(f"Over {m[1]} BPM")), 1)
    cut(rf"\b{B} ?(?:bpm)? ?(?:\+|plus|and up|or faster)(?: ?bpm)?", lambda m: (setattr(w, "bpm", (float(m[1]), (w.bpm or (0, 999))[1])), w.said.append(f"Over {m[1]} BPM")), 1)
    cut(rf"\b(?:at|around|about|roughly) {B}{NO}(?: ?bpm)?\b", lambda m: (setattr(w, "bpm", (float(m[1]) - 3, float(m[1]) + 3)), w.said.append(f"Around {m[1]} BPM")), 1)
    cut(rf"\b{B} ?bpm\b", lambda m: (setattr(w, "bpm", (float(m[1]) - 3, float(m[1]) + 3)), w.said.append(f"Around {m[1]} BPM")), 1)

    # --- where (the shape of the night). "house party" is a place, not house music
    for rx, name, curve in PLACES:
        if re.search(rf"\b(?:{rx})", t):
            cut(rf"\b(?:{rx})(?:s\b|\b)")
            if not w.shape:
                w.shape, w.curve = name, curve
                if curve[0] < .4 and re.search(r"\bthen (?:\w+ )?(?:danc\w+|party|club)", t):
                    w.shape, w.curve = name + ", then dancing", [curve[0], .55, .9, .85]
    cut(r"\b(?:at|in) (?:my|our|his|her|their|a friends?) (?:house|place|home|flat|apartment)\b")

    # --- which music
    have = sorted({g for s in songs for g in (x.replace("&", "and") for x in kinds(s)) if len(g.strip()) > 2}, key=len, reverse=True)
    words = sorted(set(GENRES) | set(SAME) | {h.strip() for h in have}, key=len, reverse=True)
    G = "|".join(re.escape(x) for x in words)
    found = []
    for m in re.finditer(rf"\b({G})\b", t):
        before = t[max(0, m.start() - 26):m.start()]
        g = SAME.get(m[1], m[1])
        if re.search(r"\b(?:no|without|except|not|avoid|skip|never|nothing)(?: any| too much| really| more)?(?: \w+(?: \w+)? (?:or|and))? $", before):
            w.no.append(g)
        elif re.search(r"\b(?:a bit of|a little|a little bit of|some|a few|touch of|hint of|bits of|sprinkle of|couple of)(?: \w+)? $", before) and (found or w.genres):
            w.side.append(g)
        else:
            found.append((m.start(), g))
    seq = [g for i, (_, g) in enumerate(found) if g not in [x for _, x in found[:i]]]
    w.genres = seq
    if len(seq) > 1:
        a, b = found[0][0], found[-1][0]
        w.phases = w.phases or bool(re.search(r"\b(?:then|into|to|before|end(?:ing|s)?|finish(?:ing)?|moving|later)\b", t[a:b]))
    cut(rf"\b(?:{G})\b")
    if seq:
        w.said.append((" then " if w.phases else ", ").join(map(_name, seq)))
    if w.side:
        w.said.append("A bit of " + ", ".join(map(_name, w.side)))
    if w.no:
        w.said.append("No " + ", ".join(map(_name, w.no)))

    # --- how the energy moves
    def level(s):
        return next((v for rx, v in WORDS if re.fullmatch(rx, s.strip())), None)
    pts = {}
    t = re.sub(r" +", " ", t)
    bans = []                                        # "nothing slow", "not too hard"
    cut(rf"\b(?:no|not|never|without|nothing)(?: too| any| that| so| really| very)* ({LEVEL})(?: (?:songs|tracks|stuff|music|ones|parts|moments))?\b", lambda m: bans.append(level(m[1])))
    LL = rf"({LEVEL})(?: energy)?"

    def climb(m):
        v = [level(x) for x in (m[1], m[2], m[3]) if x]
        pts.update({"start": v[0], "end": v[-1]}, **({"mid": v[1]} if len(v) == 3 else {}))
    cut(rf"\b(?:from )?{LL}(?: \w+)? ?(?:-|to|into|then)(?: (?!then)\w+)? {LL}(?:,? ?(?:-|to|then|into)(?: \w+)? {LL})?\b", climb, 1)
    at = {"start": r"(?:start(?:s|ing)?(?: off| out)?|begin(?:s|ning)?|open(?:s|ing)?|first)(?: (?:it|things|the set))?(?: with| at| from| nice and| super| really| very| out| pretty)*",
          "end": r"(?:end(?:s|ing)?|finish(?:es|ing)?|clos(?:e|es|ing))(?: (?:it|the set))?(?: with| at| on| in| super| really| very| nice and| a| on a)*"}
    for k, rx in at.items():
        cut(rf"\b{rx} ({LEVEL})\b", lambda m, k=k: pts.setdefault(k, level(m[1])), 1)
    cut(rf"\b({LEVEL})(?: \w+)? (?:at|in|for|towards|near) (?:the )?(?:very )?(start|beginning|end|middle|finish|last)(?: part| hour| half)?\b",
        lambda m: pts.setdefault({"start": "start", "beginning": "start", "middle": "mid"}.get(m[2], "end"), level(m[1])))
    cut(rf"\b(?:then |and |, )*(?:build(?:s|ing)?(?: it)?(?: up)?|go(?:es|ing)?|ris(?:e|es|ing)|ramp(?:s|ing)?(?: up)?|get(?:s|ting)?|move|into|up)(?: slowly| gradually| up)*(?: in)?(?: to)?(?: a| the| something| really| super| more)* ({LEVEL})\b",
        lambda m: pts.setdefault("end" if "end" not in pts else "mid", level(m[1])))
    if cut(r"\b(?:build(?:s|ing)? (?:it )?up|slow(?:ly)? build|gradual(?:ly)?(?: build| up)?|ramp(?:s|ing)? up|get(?:s|ting)? (?:harder|louder|faster|more intense)|ris(?:e|es|ing) energy|crescendo|build(?:s|ing)?(?= ))\b"):
        pts.setdefault("start", .3)
        pts.setdefault("end", .95)
    if cut(r"\b(?:wind(?:s|ing)? (?:it )?down|cool(?:s|ing)? (?:it )?down|calm(?:s|ing)? down|come down|bring it down|cooldown)\b"):
        pts["down"] = 1
    flat = [v for rx, v in WORDS for _ in cut(rf"\b(?:keep it |all |the whole time |really |very )?(?:{rx})\b")]
    if pts.pop("down", 0):                           # from wherever the night is, down
        a = pts.get("start", w.curve[0] if w.shape else sum(flat) / len(flat) if flat else .8)
        z = max(.08, min(.25, a - .12))
        pts = {"start": a, "mid": pts.get("mid", pts.get("end", max(w.curve) if w.shape else a if flat or a > .6 else .9)), "end": z}
    elif flat and "start" in pts and "end" not in pts:
        pts["end"] = flat[-1]                        # "start mellow, then hype"
    elif flat and "end" in pts and "start" not in pts:
        pts["start"] = flat[0]
    if pts:
        a = pts.get("start", (w.curve[0] if w.shape else .35 if pts.get("end", 1) > .5 else .85))
        z = pts.get("end", (w.curve[-1] if w.shape else .9 if a < .6 else .6))
        w.curve = [a, pts["mid"], z] if "mid" in pts else [a, a + (z - a) * .45, z] if z >= a else [a, max(a, .8), z]
        a, m, z = _say(w.curve[0]), _say(max(w.curve[1:-1])), _say(w.curve[-1])
        w.shape = f"{a}, then {m.lower()}, then {z.lower()}" if max(w.curve[1:-1]) > max(w.curve[0], w.curve[-1]) + .2 and m not in (a, z) \
            else f"{a} to {z.lower()}" if a != z else f"{a} all the way"
    elif flat:
        v = sum(flat) / len(flat)
        w.curve = [max(.05, v - .08), v, min(.98, v + .05), v]
        w.shape = f"{_say(v)} all the way"
    lows, highs = [v for v in bans if v is not None and v < .4], [v for v in bans if v is not None and v > .8]
    if lows:
        w.curve = [max(.5, v) for v in w.curve]
        w.shape = (w.shape + ", " if w.shape and not flat and not pts else "") + "nothing slow"
    if highs:
        w.curve = [min(.66, v) for v in w.curve]
        w.shape = (w.shape + ", " if w.shape else "") + "nothing too hard"
    w.shape = w.shape[:1].upper() + w.shape[1:]
    w.said.append(w.shape or "Builds up, then eases off")

    # --- the rest
    if cut(r"\b(?:quick|short|fast) (?:mix(?:es|ing)?|cuts?|transitions?)\b|\bdrop to drop\b"):
        w.short = True
        w.said.append("Quick mixes")
    if cut(r"\b(?:all )?in key\b|\bharmonic(?:ally)?(?: mix(?:ing|ed)?)?\b|\bkeys? (?:must|have to|should) (?:fit|match)\b"):
        w.strict = True
        w.said.append("Keys must fit")
    if cut(r"\b(?:i )?(?:havent|have not|never|not) (?:been )?played(?: yet| before| out)?\b|\bunplayed\b"):
        w.unplayed = True
        w.said.append("Not played before")
    if cut(r"\b(?:new(?:est)?|recent(?:ly added)?|latest|fresh) (?:songs|tracks|music|stuff|ones|tunes)?"):
        w.recent = True
        w.said.append("Newest in your library")

    def star(m):
        w.stars = int(m[1])
        w.said.append(f"{m[1]} stars or more")
    cut(r"\b([1-5]) ?\+?(?: or more| plus)? stars?\b(?: or more| and up)?", star, 1)
    if cut(r"\b(?:my )?(?:favou?rites?|top rated|best rated)\b"):
        w.stars = max(w.stars, 4)
        w.said.append("4 stars or more")

    def dec(m):
        y = int(m[1])
        y += 0 if y > 1000 else 1900 if y >= 30 else 2000
        w.years = (y, y + 9)
        w.said.append(f"From the {y}s")
    cut(r"\b(?:the |from the |early |late )?((?:19|20)?\d0)s\b", dec, 1)
    rest = [x for x in re.findall(r"[\w&]+", t) if x not in STOP and (len(x) > 2 or re.search(r"\d", x))]
    w.unused = list(dict.fromkeys(rest))[:6]
    return w


def _name(g: str) -> str:
    return " ".join(x if x in ("and", "of") else x.upper() if x in ("uk", "edm", "r&b") else x.capitalize() for x in g.split())


def _say(v: float) -> str:
    return "Chill" if v < .34 else "Medium" if v < .7 else "High energy"


def clock_words(m: float) -> str:
    h, r = divmod(int(round(m)), 60)
    return " ".join(x for x in ((f"{h} hour" + ("s" if h != 1 else "")) if h else "", f"{r} min" if r else "") if x)


def tagid(x: str) -> str:
    """How a genre or playlist name is compared; one of only signs and emoji keeps them."""
    return plain(x) or str(x or "").strip().lower()


def kinds(s) -> list[str]:
    """The genres of a song: his own word whole, rekordbox's taken apart."""
    return [tagid(s.genre)] if s.own else [plain(x) for x in re.split(r"[;,/|]", s.genre or "")]


def _has(tags: str, g: str) -> float:
    """How well a song's tags fit a genre: 1 it is that, .8 a kind of it (Tech House for house), 0 not."""
    if g in ("edm", "electronic", "dance"):
        return .8 if re.search(r"\b(edm|electro\w*|dance|house|techno|trance|garage|bass|dubstep|trap|hardstyle|big room)\b", tags) else 0
    m = [x.strip() for x in tags.split("|")]
    alt = g.replace("and", "&") if " and " in g else g
    if g in m or alt in m:
        return 1
    return .8 if any(re.search(rf"\b{re.escape(x)}\b", tags) for x in (g, alt)) else 0


# ---------------------------------------------------------------------------- where a song comes in and goes out

def way_in(s: Song) -> float:
    return s.parts[0]["start"] if s.parts else 0.0


def way_out(s: Song, short: bool = False) -> float:
    """When the next song starts: at the outro, or with quick mixes when the first drop is over."""
    if s.parts:
        if short:
            i = next((i for i, p in enumerate(s.parts) if p["label"] == "Drop"), None)
            if i is not None and i + 1 < len(s.parts):
                return s.parts[i + 1]["start"]
        if s.parts[-1]["label"] == "Outro" and len(s.parts) > 1:
            return s.parts[-1]["start"]
    bar = 240 / s.bpm if s.bpm else 2.0
    full = max(30.0, s.length - 16 * bar)
    return min(full, 150.0) if short else full


def on_beat(s: Song, t: float) -> float:
    """The bar line nearest to t."""
    if s.beat0 is None or not s.bpm:
        return t
    bar = 240 / s.bpm
    x = s.beat0 + round((t - s.beat0) / bar) * bar
    return x if x >= -.001 else x + bar


def on_air(s: Song, short: bool = False) -> float:
    return max(20.0, way_out(s, short) - way_in(s))


def pad_at(s: Song, t: float, *names) -> int | None:
    for n in names:
        if n in s.pads and abs(s.times.get(n, -9) - t) < .6:
            return s.pads[n] + 1
    return next((p + 1 for n, p in s.pads.items() if abs(s.times.get(n, -9) - t) < .06), None)


def bars_in(s: Song, first: bool) -> int:
    if not s.parts:
        return 16
    p = s.parts[0 if first else -1]
    return max(4, int(p.get("bars") or 16))


def hand_over(a: Song, b: Song, short: bool = False) -> dict:
    pct, f = tempo_step(a.bpm, b.bpm)
    out, inn = on_beat(a, way_out(a, short)), max(0.0, on_beat(b, way_in(b)))
    bars = min(16, max(2, int(bars_in(b, True) * f)), 8 if short else bars_in(a, False)) if a.heard and b.heard else 16
    clash = _sung(a, out, out + bars * 240 / a.bpm) and _sung(b, inn, inn + bars * 240 / b.bpm) if a.bpm and b.bpm else False
    word = key_word(a.key, b.key)
    bad = [x for x in ("keys clash" if word == "keys clash" else "", "big tempo jump" if abs(pct) > 6 else "", "both have vocals here" if clash else "") if x]
    return {"out": round(out, 3), "in": round(inn, 3), "bars": bars, "pct": round(pct, 3), "to": round(a.bpm / f, 1), "half": f != 1.0, "key": word, "ok": not bad, "bad": bad,
            "pad_out": pad_at(a, out, "Outro", "Mix out"), "pad_in": pad_at(b, inn, "Intro"), "sure": a.heard and b.heard}


def _sung(s: Song, a: float, b: float) -> bool:
    return sum(max(0, min(b, y) - max(a, x)) for x, y in s.vocals) > .4 * (b - a)


# ---------------------------------------------------------------------------- picking and ordering

def target(curve: list, x: float) -> float:
    return float(np.interp(min(1, max(0, x)), np.linspace(0, 1, len(curve)), curve))


def pool(w: Wish, songs: list[Song]) -> list[Song]:
    """The songs that may be used. A rule that leaves too little is dropped, and that is said."""
    out = [s for s in songs if s.bpm and s.path not in w.skip and not any(_has(s.tags, g) for g in w.no)]
    keep = {w.first, w.last, *w.must}
    need = w.count or max(3, round(w.minutes / (2.2 if w.short else 4.5)))

    def rule(L, ok, short, few):
        yes = [s for s in L if ok(s) or s.path in keep]
        hits = sum(1 for s in yes if ok(s))
        if not hits:
            w.notes.append(short)
            return L
        if hits < min(need, 6):
            w.notes.append(few.format(n=hits))
        return yes
    if w.bpm:
        lo, hi = w.bpm
        out = rule(out, lambda s: any(lo - .5 <= s.bpm * f <= hi + .5 for f in (1, .5, 2)), "None of your songs are at that tempo, so I left the tempo open.", "Only {n} of your songs are at that tempo.")
    if w.years:
        out = rule(out, lambda s: w.years[0] <= s.year <= w.years[1], "Your songs don’t say which year they’re from, so I left that open.", "Only {n} of your songs are from then.")
    if w.stars:
        out = rule(out, lambda s: s.stars >= w.stars, "None of your songs have that many stars in rekordbox, so I left the stars open.", "Only {n} songs have that many stars.")
    if w.unplayed:
        out = rule(out, lambda s: s.plays == 0, "rekordbox doesn’t say which songs you’ve played, so I left that open.", "Only {n} songs haven’t been played yet.")
    if w.recent and any(s.added for s in out):
        new = sorted((s.added for s in out), reverse=True)
        since = new[min(len(new) - 1, max(need * 2, len(new) // 4))]
        out = rule(out, lambda s: s.added >= since, "", "Only {n} songs are new.")
    want = w.genres + w.side
    if want:
        tagged = [s for s in out if s.genre]
        for g in list(want):                          # no "Hard Techno" in the library, but techno
            up = g.split()[-1]
            if up != g and up in GENRES and not any(_has(s.tags, g) for s in songs) and any(_has(s.tags, up) for s in out):
                w.notes.append(f"None of your songs are marked {_name(g)}, so I used {_name(up)}.")
                w.genres, w.side = ([up if x == g else x for x in L] for L in (w.genres, w.side))
                want = [up if x == g else x for x in want]
        miss = [g for g in want if not any(_has(s.tags, g) for s in out)]
        gone = [g for g in miss if any(_has(s.tags, g) for s in songs)]          # he has it, the other rules left it out
        if len(miss) == len(want):
            w.notes.append(f"None of your songs are marked {_or(miss)}. {'Most have no genre in rekordbox. ' if len(tagged) < len(out) / 2 else ''}I went by energy, key and tempo instead.")
            w.genres, w.side, w.phases = [], [], False
        else:
            if gone:
                w.notes.append(f"None of your {_or(gone)} songs fit the rest of what you asked for.")
            if set(miss) - set(gone):
                w.notes.append(f"None of your songs are marked {_or([g for g in miss if g not in gone])}.")
            if miss:
                w.genres, w.side = [g for g in w.genres if g not in miss], [g for g in w.side if g not in miss]
            yes = [s for s in out if any(_has(s.tags, g) for g in w.genres + w.side) or s.path in keep]
            if len(yes) < min(need, 6):
                w.notes.append(f"Only {len(yes)} of your songs {'is' if len(yes) == 1 else 'are'} marked {_or(w.genres + w.side)}.")
            out = yes
    return out


def _or(L):
    L = [_name(x) for x in L]
    return L[0] if len(L) == 1 else ", ".join(L[:-1]) + " or " + L[-1]


def _costs(P: list[Song]):
    n = len(P)
    keys = sorted({s.key for s in P})
    ki = np.array([keys.index(s.key) for s in P])
    kc = np.array([[key_cost(a, b) for b in keys] for a in keys])
    lb = np.log2(np.array([s.bpm for s in P]))
    return n, ki, kc, lb


def _tempo_cost(d: np.ndarray) -> np.ndarray:
    d = np.abs(d)
    p = np.minimum(d, np.minimum(np.abs(d - 1), 9)) * 69.3          # percent; half and double time are the same beat
    half = np.abs(d - 1) < d
    return np.where(p <= 3, p * .06, .18 + (p - 3) * .35) + np.where(p > 8, 3, 0) + np.where(half, .5, 0)


def build(w: Wish, songs: list[Song], keep: dict[int, str] | None = None, seed: int = 0, width: int = 28) -> list[Song]:
    """The set. keep: {place: path} songs that stay where they are. seed: another number, another set."""
    P = list(w.pool)
    by = {s.path: s for s in songs}
    keep = {int(i): p for i, p in (keep or {}).items() if p in by}
    have = {s.path for s in P}
    P += [by[p] for p in dict.fromkeys([*keep.values(), w.first, w.last, *w.must]) if p and p in by and p not in have and by[p].bpm]
    if not P:
        return []
    idx = {s.path: i for i, s in enumerate(P)}
    n, ki, kc, lb = _costs(P)
    E = np.array([_en(w, s) for s in P])
    L = np.array([on_air(s, w.short) for s in P]) / 60
    rnd = np.random.default_rng(seed)
    noise = rnd.random(n) * (.5 if seed else .02)
    main = np.array([max([_has(s.tags, g) for g in w.genres] or [1]) for s in P])
    side = np.array([max([_has(s.tags, g) for g in w.side] or [0]) for s in P])
    gcost = np.where(main > 0, (1 - main) * .5, np.where(side > 0, .55, 1.2)) if w.genres or w.side else np.zeros(n)
    art = {}
    A = np.array([art.setdefault(plain(s.artist) or f"?{i}", len(art)) for i, s in enumerate(P)])
    ttl = {}
    T = np.array([ttl.setdefault((base_title(s.title), plain(s.artist)[:12] if len(base_title(s.title)) < 5 else ""), len(ttl)) for s in P])
    if w.first in idx:
        keep.setdefault(0, w.first)
    last = idx.get(w.last)
    lockd = {i: idx[p] for i, p in keep.items() if p in idx}
    turn = [np.array([0 if (h := _has(s.tags, g)) == 1 else .35 if h else 1.6 for s in P]) for g in w.genres] if w.phases else []
    held = set(lockd.values()) | ({last} if last is not None else set())
    total = w.minutes
    if w.count:
        total = float(np.median(L)) * w.count
    beam = [(0.0, 0.0, [], frozenset(T[list(held)].tolist()) if held else frozenset())]
    done = []
    reserve = L[last] if last is not None else 0
    for step in range(min(400, n)):
        nxt = []
        for cost, used, seq, gone in beam:
            left = w.count - len(seq) if w.count else None
            if (left is not None and left <= (last is not None)) or (left is None and used + reserve >= total - .45 * (np.mean(L[seq]) if seq else 0)):
                fin = seq + [last] if last is not None and last not in seq else seq
                c = cost + (float(kc[ki[seq[-1]], ki[last]] + _tempo_cost(lb[last] - lb[seq[-1]])) if last is not None and seq else 0)
                done.append((c / max(1, len(fin)), fin))
                continue
            x = (used + .5 * float(np.median(L))) / max(total, 1)
            c = 2.6 * np.abs(E - target(w.curve, x)) + gcost + noise
            if w.phases and len(w.genres) > 1:
                c = c + turn[min(len(turn) - 1, int(x * len(turn)))]
            if w.bpm_line:
                tb = math.log2(w.bpm_line[0] + (w.bpm_line[1] - w.bpm_line[0]) * min(1, x))
                c = c + np.minimum(np.abs(lb - tb), np.minimum(np.abs(lb - tb - 1), np.abs(lb - tb + 1))) * 69.3 * .3
            if seq:
                j = seq[-1]
                k = kc[ki[j]][ki]
                c = c + (1.0 if not w.strict else 1.4) * k + (3.0 * (k > .2) if w.strict else 0) + _tempo_cost(lb - lb[j])
                if len(seq) > 2 and ki[seq[-1]] == ki[seq[-2]] == ki[seq[-3]]:
                    c = c + (ki == ki[j]) * .15          # not the whole night in one key
                for back, p in enumerate(reversed(seq[-5:])):
                    c = c + (A == A[p]) * (1.4 if back < 2 else .8)
                if w.side and not w.genres == [] and sum(1 for p in seq[-3:] if main[p] == 0):
                    c = c + (main == 0) * 1.2
            here = len(seq)
            if here in lockd:
                i = lockd[here]
                nxt.append((cost + float(c[i]), used + L[i], seq + [i], gone))
                continue
            if here + 1 in lockd:
                i = lockd[here + 1]
                c = c + kc[ki[i]][ki] + _tempo_cost(lb - lb[i])
            c = np.where(np.isin(T, list(gone)), np.inf, c) if gone else c
            for i in np.argsort(c)[:10]:
                if np.isfinite(c[i]):
                    nxt.append((cost + float(c[i]), used + L[i], seq + [int(i)], gone | {int(T[i])}))
        if not nxt:
            done += [(c / max(1, len(s)) + 5, s + ([last] if last is not None and last not in s else [])) for c, _, s, _ in beam if s] if not done else []
            break
        nxt.sort(key=lambda b: b[0] / max(1, len(b[2])))
        seen, beam = set(), []
        for b in nxt:                                # not thirty times the same set with two songs the other way round
            k = (b[2][-1], frozenset(b[2]))
            if k not in seen:
                seen.add(k)
                beam.append(b)
            if len(beam) >= width:
                break
        if len(done) >= width:
            break
    if not done:
        done = [(c, s) for c, _, s, _ in beam]
    best = min(done, key=lambda d: d[0])[1]
    out = [P[i] for i in best]
    fixed = {i for i in keep} | ({len(out) - 1} if last is not None else set())
    for p in dict.fromkeys([*w.must, *keep.values()]):   # asked for, or kept past the new end: goes where it hurts least
        if p in idx and all(s.path != p for s in out):
            m = by[p]
            free = [i for i in range(len(out)) if i not in fixed]
            if not free:
                out.append(m)
                continue
            i = min(free, key=lambda i: _fit(w, out, i, m))
            out[i] = m
            fixed.add(i)
    return out


def _fit(w: Wish, seq: list[Song], i: int, s: Song) -> float:
    c = 2.6 * abs(_en(w, s) - target(w.curve, (i + .5) / max(1, len(seq))))
    for j, other in ((i - 1, True), (i + 1, False)):
        if 0 <= j < len(seq):
            c += key_cost(seq[j].key, s.key) * (2 if w.strict else 1) + float(_tempo_cost(np.array([math.log2(s.bpm / seq[j].bpm)]))[0])
            c += 1.4 * (plain(seq[j].artist) == plain(s.artist) != "")
    if w.genres:
        c += (1 - max(_has(s.tags, g) for g in w.genres)) * 1.2
    return c


def others(w: Wish, seq: list[Song], i: int, n: int = 6) -> list[dict]:
    used = {(base_title(s.title)) for s in seq}
    P = [s for s in w.pool if base_title(s.title) not in used]
    L = sorted(P, key=lambda s: _fit(w, seq, i, s))[:n]
    out = []
    for s in L:
        t = list(seq)
        t[i] = s
        a = hand_over(t[i - 1], s, w.short) if i else None
        b = hand_over(s, t[i + 1], w.short) if i + 1 < len(t) else None
        out.append({**brief(s), "energy": _en(w, s), "in_ok": a["ok"] if a else True, "out_ok": b["ok"] if b else True,
                    "why": "; ".join(dict.fromkeys(x for h in (a, b) if h for x in h["bad"])) or "fits on both sides"})
    return out


def drop_at(s: Song) -> float:
    """Where to start to hear what the song is about."""
    return round(next((x["start"] for x in s.parts if x["label"] == "Drop"), s.length * .4), 2)


def brief(s: Song) -> dict:
    return {"path": s.path, "title": s.title, "artist": s.artist, "bpm": round(s.bpm, 1), "key": s.key, "energy": s.energy, "heard": s.heard, "genre": s.genre, "ear": _name(s.ear) if s.ear else "",
            "length": round(s.length, 1), "drop": drop_at(s)}


def check(w: Wish, seq: list[Song]) -> dict:
    """The set as the page shows it: times, curve, hand-overs, and what is thin in the library."""
    rows, t = [], 0.0
    for i, s in enumerate(seq):
        d = on_air(s, w.short) if i + 1 < len(seq) else max(on_air(s, w.short), s.length - way_in(s) if not w.short else 0)
        rows.append({**brief(s), "energy": _en(w, s), "at": round(t, 1), "plays": round(d, 1), "parts": s.parts,
                     "next": hand_over(s, seq[i + 1], w.short) if i + 1 < len(seq) else None})
        t += d
    for r in rows:
        r["goal"] = round(target(w.curve, (r["at"] + r["plays"] / 2) / max(t, 1)), 3)
    notes = list(w.notes)
    ask = w.count or 0
    if ask and len(seq) < ask:
        notes.append(f"You asked for {ask} songs. {len(seq)} fit.")
    elif not ask and seq and t / 60 < w.minutes * .85:
        notes.append(f"Your library has {clock_words(t / 60)} of music for this, not {clock_words(w.minutes)}.")
    miss = [r for r in rows if r["goal"] - r["energy"] > .28]
    over = [r for r in rows if r["energy"] - r["goal"] > .28]
    for L, word in ((miss, "harder"), (over, "calmer")):
        if len(L) >= 2:
            b = sorted(r["bpm"] for r in L)
            span = f"around {b[len(b) // 2]:.0f} BPM" if b[-1] - b[0] < 8 else f"between {b[0]:.0f} and {b[-1]:.0f} BPM"
            notes.append(f"What’s missing: {word} songs {span}. {len(L)} places here would be better with one.")
    return {"rows": rows, "length": round(t, 1), "said": w.said, "unused": w.unused, "notes": notes, "curve": w.curve, "short": w.short,
            "rough": sum(1 for r in rows if r["next"] and not r["next"]["ok"])}
