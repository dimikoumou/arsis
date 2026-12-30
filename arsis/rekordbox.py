"""rekordbox XML in/out.

Out: a DJ_PLAYLISTS XML with hot cues (pads A-H) + memory cues for every phrase boundary,
     and a "Arsis" playlist. Import it via rekordbox's "rekordbox xml" view -> Import to Collection.
In:  read BPM + beatgrid (TEMPO) from a collection XML exported by rekordbox, so analysis uses
     rekordbox's (or your corrected) grid instead of Arsis's own estimate.
"""
from __future__ import annotations

import math
import os
import re
import sys
import unicodedata
import urllib.parse
from dataclasses import dataclass, field
import xml.etree.ElementTree as ET

from .analysis import Analysis, Grid

COLORS = {  # rekordbox hot-cue RGB
    "Intro": (170, 114, 255),    # purple
    "Groove": (16, 177, 150),
    "Break": (150, 150, 160),
    "Build": (224, 100, 27),     # orange
    "Drop": (230, 40, 40),       # red
    "Verse": (180, 190, 4),      # yellow-green (orange is Build)
    "Vocal": (255, 80, 200),
    "Outro": (20, 40, 160),      # dark blue
    "Key": (120, 200, 255),
}


KEY_MIN_MARGIN = 0.06   # write Arsis's key only when the winner beats the runner-up by this much
_SAFE = "/()!$&'*+,;=:@~"      # rekordbox leaves these unescaped (e.g. "(Original Mix)")


def path_to_location(path: str) -> str:
    return "file://localhost" + urllib.parse.quote(os.path.abspath(path), safe=_SAFE)


def location_to_path(loc: str) -> str:
    p = loc.replace("file://localhost", "", 1)
    return norm_path(urllib.parse.unquote(p))


def norm_path(p: str) -> str:
    """Absolute, NFC-normalised path: macOS may hand out "é" decomposed (NFD) while rekordbox's
    Location has it composed, or the other way round. All track lookups use this form."""
    return unicodedata.normalize("NFC", os.path.abspath(os.path.expanduser(p)))


# Which cues are Arsis's? Only cues known to be ours are ever replaced; everything else is the
# user's and goes back unchanged.
#  1. Ledger: (pad, start, name) of every cue Arsis wrote (out/ledger.json), exact match. A cue the
#     user moved, renamed or put on another pad is the user's from then on.
#  2. Old marker: version 0.5 ended its names in " ·" ("Drop ·"); still recognised, no longer written
#     (it was visible in rekordbox: Feedback round 2, item 10).
#  3. Legacy: cues from <= 0.4 (no marker, no ledger), only on tracks Arsis had processed by then
#     (frozen list) and only with Arsis vocabulary.
# A user cue named "Drop" that Arsis did not write is therefore never replaced.
MARKER = ""                      # optional suffix for new cues ([names] marker), normally none
OLD_MARKER = " ·"
LEDGER_MS = 0.003                # rekordbox rounds cue times to 1 ms
_LABELS = "Intro|Groove|Verse|Break|Build|Drop|Outro"
_VOX = rf"Vocal in( \(({_LABELS})\)( \d+)?)?|Vocal out( \d+)?|Vocals( \d+)?, \d+ bars|Acapella, \d+ bars|" \
       rf"Instrumental( \d+)?, \d+ bars|Vox"
OURS = re.compile(rf"^(({_LABELS})( \d+)?( #\d+)?(, \d+ bars)?|Phrase|Loop (Intro|Outro) \d+|{_VOX}|Mix in|Mix out|"
                  rf"Key → \d{{1,2}}[AB])( \+ (Vocal in|Vocal out|Vocal section|Acapella|Instrumental|Mix in|Mix out))*$")


def marked(name: str) -> str:
    return name + MARKER


def has_marker(name: str) -> bool:
    return any(name.endswith(m) and bool(OURS.match(name[: -len(m)].rstrip()))
               for m in {MARKER.strip(), OLD_MARKER.strip()} - {""})


_CODE = {"Intro": "I", "Groove": "G", "Verse": "V", "Break": "B", "Build": "U", "Drop": "D", "Outro": "O"}
STRUCT = re.compile(r"^([IGVBUDO]\d+ )*[IGVBUDO]\d+$")     # Arsis's structure string in Comments


def structure_string(a: Analysis) -> str:
    """e.g. "I16 G16 G32 B20 D68 O8": one letter per section (as in the hand-label codes) + bars."""
    return " ".join(f"{_CODE.get(s.label, 'G')}{s.end_bar - s.start_bar}" for s in a.sections)


@dataclass
class RBTrack:
    grid: Grid
    marks: list = field(default_factory=list)       # the track's POSITION_MARK attributes (dicts)
    location: str = ""                              # rekordbox's own Location string (reused verbatim)
    tonality: str = ""                              # rekordbox's key ("" = not analysed)
    comments: str = ""                              # rekordbox's Comments field
    name: str = ""                                  # rekordbox's title (Name); import would replace it
    attrs: dict = field(default_factory=dict)       # all of rekordbox's TRACK tags (copied back verbatim)
    tempos: list = field(default_factory=list)      # rekordbox's TEMPO entries (its grid, copied back)
    grid_problem: str = ""                          # why the grid can't be used ("" = fine)
    ledger: list = field(default_factory=list)      # [(num, start, name)] Arsis wrote before
    legacy: bool = False                            # processed by Arsis <= 0.4 (unmarked cues)
    taken: list = field(default_factory=list)       # [(num, start, name)]: cues of the user's own that he replaced
                                                    # in the app: exactly these don't go back into rekordbox
    redo: bool = False                              # the user asked for this track, hand-finished or not

    def is_ours(self, m: dict) -> bool:
        name = m.get("Name", "")
        if has_marker(name):
            return True
        try:
            num, start = int(m.get("Num", "-1")), float(m.get("Start", "nan"))
        except ValueError:
            return False
        if any(num == n and name == nm and abs(start - st) <= LEDGER_MS for n, st, nm in self.ledger):
            return m.get("Type") != "4" or "Loop" in name      # he made a loop of it: his from then on
        return self.legacy and bool(OURS.match(name.strip()))

    @property
    def ours_marks(self) -> list:
        return [m for m in self.marks if self.is_ours(m)]

    @property
    def user_marks(self) -> list:
        return [m for m in self.marks if not self.is_ours(m) and not self.is_taken(m)]

    def is_taken(self, m: dict) -> bool:
        try:
            num, start = int(m.get("Num", "-1")), float(m.get("Start", "nan"))
        except ValueError:
            return False
        return any(num == n and m.get("Name", "") == nm and abs(start - t) <= LEDGER_MS for n, t, nm in self.taken)

    @property
    def user_pads(self) -> set:
        return {int(m["Num"]) for m in self.user_marks if int(m.get("Num", "-1")) >= 0}

    @property
    def user_memory(self) -> int:
        """The user's own memory cues / loops (they count against rekordbox's 10 per track)."""
        return sum(1 for m in self.user_marks if int(m.get("Num", "-1")) < 0)

    @property
    def user_memory_times(self) -> list:
        """Where they are: rekordbox keeps one memory cue per position, so ours must never land on his."""
        return [t for m in self.user_marks if int(m.get("Num", "-1")) < 0 and (t := _num(m.get("Start"))) is not None]

    @property
    def user_hot_times(self) -> list:
        return [float(m["Start"]) for m in self.user_marks if int(m.get("Num", "-1")) >= 0]


def apply_ledger(tracks: dict, ledger: dict, legacy=(), settings: dict | None = None) -> None:
    """Tell every RBTrack which of its cues Arsis wrote. A file that was moved keeps its cues'
    history: entries are looked up by path, else by file name (they still must match pad + time + name)."""
    by_file: dict[str, list] = {}
    for p, rows in ledger.items():
        by_file.setdefault(os.path.basename(p), []).extend(rows)
    legacy = set(legacy)
    for p, rb in tracks.items():
        rb.ledger = [tuple(x) for x in ledger.get(p, []) + by_file.get(os.path.basename(p), [])]
        rb.legacy = p in legacy
        take = (((settings or {}).get(p) or {}).get("cues") or {}).get("take") or {}
        rb.taken = [(int(k), v[0], v[1]) for k, v in take.items()]


def _num(x, default=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def read_tracks(xml_path: str) -> dict[str, RBTrack]:
    """Map NFC absolute file path -> RBTrack (grid + existing cues + tags), from a rekordbox
    collection XML. Tracks without a usable grid are included with grid=None and grid_problem set."""
    out = {}
    root = ET.parse(xml_path).getroot()
    coll = root.find("COLLECTION")
    for tr in (coll.findall("TRACK") if coll is not None else []):
        loc = tr.get("Location")
        if not loc:
            continue
        path = location_to_path(loc)
        if path in out:          # the same file twice in the collection: keep the first entry
            continue
        tempos = tr.findall("TEMPO")
        grid, problem = None, ""
        t0 = tempos[0] if tempos else None
        bpm = _num(t0.get("Bpm")) if t0 is not None else None
        inizio = _num(t0.get("Inizio")) if t0 is not None else None
        if not tempos or not bpm or bpm <= 0 or inizio is None:
            problem = "no beatgrid in rekordbox (analyse the track in rekordbox, then export again)"
        elif any(t.get("Metro", "4/4") != "4/4" for t in tempos):
            problem = f"not in 4/4 (rekordbox grid says {t0.get('Metro')})"
        else:
            battito = int(_num(t0.get("Battito"), 1))
            period = 60.0 / bpm
            downbeat = inizio + ((5 - battito) % 4) * period
            # a first bar that starts at 0:00 but whose line falls a hair before it: rekordbox then
            # writes Battito=2 at beat 2, and counts "1.1" from the second bar. It is still bar 1.
            if battito != 1 and downbeat - 4 * period >= -0.03:
                downbeat -= 4 * period
            # rekordbox often writes extra TEMPO entries that lie on the same constant grid; anything
            # else (a real tempo change or a grid shift) is refused: cues would land off the grid
            for t in tempos[1:]:
                tb, ti = _num(t.get("Bpm"), 0), _num(t.get("Inizio"), 0)
                k = (ti - inizio) / period
                beat_ok = abs(k - round(k)) * period < 0.005 and \
                    (round(k) + battito - 1) % 4 + 1 == int(_num(t.get("Battito"), 1))
                if abs(tb - bpm) > 0.005 or not beat_ok:
                    problem = f"tempo change or grid shift at {ti:.1f}s (Arsis needs one steady grid)"
                    break
            if not problem:
                grid = Grid(bpm=bpm, first_beat=inizio, downbeat=downbeat, downbeat_confidence=1.0,
                            source="rekordbox")
        out[path] = RBTrack(grid=grid, marks=[dict(m.attrib) for m in tr.findall("POSITION_MARK")],
                            location=loc, tonality=tr.get("Tonality", ""),
                            comments=tr.get("Comments", ""), name=tr.get("Name", ""),
                            attrs=dict(tr.attrib), tempos=[dict(t.attrib) for t in tempos],
                            grid_problem=problem)
    return out


def playlist_paths(xml_path: str, name: str) -> list[str] | None:
    """Paths of the tracks in the rekordbox playlist called `name` (any folder depth), in playlist
    order; None if there is no such playlist."""
    root = ET.parse(xml_path).getroot()
    by_id = {t.get("TrackID"): location_to_path(t.get("Location"))
             for t in root.iter("TRACK") if t.get("Location") and t.get("TrackID")}
    pl = root.find("PLAYLISTS")
    for node in (pl.iter("NODE") if pl is not None else []):
        if node.get("Type") == "1" and node.get("Name") == name:
            out = []
            for t in node.findall("TRACK"):
                k = t.get("Key", "")
                p = location_to_path(k) if node.get("KeyType") == "1" else by_id.get(k)
                if p and p not in out:
                    out.append(p)
            return out
    return None


OUR_FOLDERS = ("Arsis playlists", "Arsis sets")


def all_playlists(xml_path: str) -> dict[str, list[str]]:
    """{playlist name: paths}, the whole file read once (playlist_paths reads it again for every name)."""
    root = ET.parse(xml_path).getroot()
    by_id = {t.get("TrackID"): location_to_path(t.get("Location"))
             for t in root.iter("TRACK") if t.get("Location") and t.get("TrackID")}
    out, pl = {}, root.find("PLAYLISTS")
    def walk(n):                                       # not into the folders we wrote ourselves
        for c in n.findall("NODE"):
            if c.get("Type") == "1":
                yield c
            elif c.get("Name") not in OUR_FOLDERS:
                yield from walk(c)
    for node in (walk(pl) if pl is not None else []):
        if node.get("Name") in out:
            continue
        ps = (location_to_path(t.get("Key", "")) if node.get("KeyType") == "1" else by_id.get(t.get("Key", ""))
              for t in node.findall("TRACK"))
        out[node.get("Name")] = list(dict.fromkeys(p for p in ps if p))
    return out


def there(xml_path: str) -> list[tuple[str, list[str]]]:
    """Every playlist in rekordbox, ours and doubles too: to see what has arrived."""
    root = ET.parse(xml_path).getroot()
    by_id = {t.get("TrackID"): location_to_path(t.get("Location")) for t in root.iter("TRACK") if t.get("Location") and t.get("TrackID")}
    pl = root.find("PLAYLISTS")
    return [(n.get("Name") or "", [p for t in n.findall("TRACK") if (p := location_to_path(t.get("Key", "")) if n.get("KeyType") == "1" else by_id.get(t.get("Key", "")))])
            for n in (pl.iter("NODE") if pl is not None else []) if n.get("Type") == "1"]


def playlist_names(xml_path: str) -> list[str]:
    root = ET.parse(xml_path).getroot()
    pl = root.find("PLAYLISTS")
    return [n.get("Name") for n in (pl.iter("NODE") if pl is not None else []) if n.get("Type") == "1"]


def read_grids(xml_path: str) -> dict[str, Grid]:
    """Map absolute file path -> Grid, from a rekordbox collection XML export."""
    return {p: t.grid for p, t in read_tracks(xml_path).items() if t.grid is not None}


WRITE_COMMENTS = False   # [comments] write = true: a structure line and "Check cues" in rekordbox's Comments
CHECK = "Check cues"     # in Comments: Arsis is unsure about this track (or refused it): review it


def comments_for(rb_comments: str, structure: str, flagged: bool) -> str:
    """The user's own comment parts, then Arsis's structure string, then Check cues if flagged.
    Earlier Arsis parts are replaced, so re-runs never pile them up."""
    parts = [x for x in (rb_comments or "").split(" | ") if x and not STRUCT.match(x) and x != CHECK]
    if not WRITE_COMMENTS:                       # what an earlier run wrote there is cleaned up
        return " | ".join(parts)
    return " | ".join(parts + ([structure] if structure else []) + ([CHECK] if flagged else []))


def write_xml(analyses: list[Analysis], out_path: str, write_grid: bool = False,
              path_map: tuple[str, str] | None = None, playlist: str = "Arsis",
              offset_ms: float = 0.0, existing: dict[str, RBTrack] | None = None,
              fills: dict[str, dict] | None = None, as_is: list[str] = (), trees: list[dict] = ()) -> None:
    """offset_ms shifts every cue (calibration if your decoder and rekordbox disagree on an MP3).
    Not needed when the grid came from rekordbox (--rb-xml): cues then sit on rekordbox's grid.

    A refused analysis (a.refused set) gets no Arsis cues at all, only the user's own cues and
    tags back, and Check cues in Comments. Output is deterministic: same input, same bytes.

    fills: {path: {"Genre": ..., "Artist": ...}} for tags that are EMPTY in rekordbox (never replaces one).
    as_is: paths of further tracks (keys of `existing`) that go in exactly as rekordbox exported them:
    playlists can only hold tracks of this file. Those with fills also join the `playlist`.
    trees: playlist folders (library.folder_tree), written next to `playlist`."""
    fills = fills or {}
    root = ET.Element("DJ_PLAYLISTS", Version="1.0.0")
    ET.SubElement(root, "PRODUCT", Name="Arsis", Version="0.1", Company="")
    as_is = [p for p in as_is if p not in {norm_path(a.path) for a in analyses}]
    coll = ET.SubElement(root, "COLLECTION", Entries=str(len(analyses) + len(as_is)))
    ids: dict[str, str] = {}

    def fill(attrs, path):
        for k, v in fills.get(path, {}).items():
            if not (attrs.get(k) or "").strip():
                attrs[k] = v
    for i, a in enumerate(analyses, start=1):
        p = os.path.abspath(a.path)
        if path_map and p.startswith(path_map[0]):
            p = path_map[1] + p[len(path_map[0]):]
        rb = (existing or {}).get(norm_path(a.path))
        # "Import To Collection" replaces a track's tags with whatever is here: a track rekordbox
        # knows gets all of its own tags back verbatim (title, artist, genre, rating = the user's
        # energy rating, colour, ...); only a track it does not know yet is named after its file
        attrs = dict(rb.attrs) if rb is not None else {}
        fill(attrs, norm_path(a.path))
        ids[norm_path(a.path)] = str(i)
        attrs.setdefault("Name", os.path.splitext(os.path.basename(a.path))[0])
        attrs.setdefault("TotalTime", str(int(round(a.duration))))
        if a.grid is not None:
            attrs.setdefault("AverageBpm", f"{a.grid.bpm:.2f}")
        attrs.update(TrackID=str(i), Location=path_to_location(p))
        if rb is not None and not path_map:
            attrs["Location"] = rb.location   # match rekordbox's own track entry exactly
        refused = bool(getattr(a, "refused", None))
        flagged = refused or bool(getattr(a, "flags", None))
        attrs["Comments"] = comments_for(rb.comments if rb else "", "" if refused else structure_string(a), flagged)
        # key: rekordbox's own wins; Arsis's only fills a gap, and only when it is clear
        if not (rb is not None and rb.tonality) and not refused and a.key and a.key_margin >= KEY_MIN_MARGIN:
            attrs["Tonality"] = a.key
        tr = ET.SubElement(coll, "TRACK", **attrs)
        if write_grid and a.grid is not None and rb is None:
            ET.SubElement(tr, "TEMPO", Inizio=f"{a.grid.downbeat:.3f}", Bpm=f"{a.grid.bpm:.2f}",
                          Metro="4/4", Battito="1")
        elif rb is not None and a.grid is not None and a.grid.source == "fixed" and not refused:
            p, n = a.grid.beat_period, 1            # it was off the kicks: the same beats, on the kicks
            at = a.grid.downbeat - math.floor(a.grid.downbeat / (4 * p)) * 4 * p
            while at - p >= 0:
                at, n = at - p, (n - 2) % 4 + 1
            ET.SubElement(tr, "TEMPO", Inizio=f"{at:.3f}", Bpm=f"{a.grid.bpm:.2f}", Metro="4/4", Battito=str(n))
            tr.set("AverageBpm", f"{a.grid.bpm:.2f}")
        elif rb is not None:                  # rekordbox's own grid goes back unchanged
            for t in rb.tempos:
                ET.SubElement(tr, "TEMPO", **t)
        if rb is not None:                    # the user's own cues go back in unchanged: rekordbox's
            # a refused track gets nothing of ours, so also a cue he had replaced goes back
            for m in ([m for m in rb.marks if not rb.is_ours(m)] if refused else rb.user_marks):   # "Import To Collection" replaces a track's cues with these
                ET.SubElement(tr, "POSITION_MARK", **m)
        for c in ([] if refused else a.cues):
            attrs = dict(Name=marked(c.name), Type="0" if c.end is None else "4",
                         Start=f"{max(0.0, c.time + offset_ms / 1000):.3f}",
                         Num=str(c.hot if c.hot is not None else -1))
            if c.end is not None:
                attrs["End"] = f"{max(0.0, c.end + offset_ms / 1000):.3f}"
            r, g, b = COLORS.get(c.label, (200, 200, 200))      # hot and memory cues are coloured
            attrs.update(Red=str(r), Green=str(g), Blue=str(b))
            ET.SubElement(tr, "POSITION_MARK", **attrs)
    for i, p in enumerate(as_is, start=len(analyses) + 1):      # verbatim: tags, grid and all cues
        rb = existing[p]
        attrs = dict(rb.attrs)
        fill(attrs, p)
        attrs["TrackID"] = ids[p] = str(i)
        tr = ET.SubElement(coll, "TRACK", **attrs)
        for t in rb.tempos:
            ET.SubElement(tr, "TEMPO", **t)
        for m in rb.marks:
            ET.SubElement(tr, "POSITION_MARK", **m)
    pls = ET.SubElement(root, "PLAYLISTS")
    top = ET.SubElement(pls, "NODE", Type="0", Name="ROOT", Count=str(1 + len(trees)))
    listed = [str(i) for i in range(1, len(analyses) + 1)] + [ids[p] for p in as_is if fills.get(p)]

    def add_playlist(parent, name, keys):
        node = ET.SubElement(parent, "NODE", Name=name, Type="1", KeyType="0", Entries=str(len(keys)))
        for k in keys:
            ET.SubElement(node, "TRACK", Key=k)

    def add_folder(parent, t):
        subs = sorted(t["folders"].values(), key=lambda x: x["name"].lower())
        if not subs:
            return add_playlist(parent, t["name"], [ids[p] for p in t["tracks"] if p in ids])
        node = ET.SubElement(parent, "NODE", Name=t["name"], Type="0", Count=str(len(subs) + bool(t["tracks"])))
        if t["tracks"]:                       # a rekordbox folder can't hold tracks itself
            add_playlist(node, t["name"], [ids[p] for p in t["tracks"] if p in ids])
        for x in subs:
            add_folder(node, x)
    add_playlist(top, playlist, listed)
    for t in trees:
        add_folder(top, t)
    ET.indent(root)
    ET.ElementTree(root).write(out_path, encoding="UTF-8", xml_declaration=True)
