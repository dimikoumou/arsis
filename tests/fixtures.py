"""Test audio with exact ground truth (HANDOFF 4.4), generated once into tests/data/ and reused (the
allin1 cache is keyed by path + mtime, so files are never rewritten once they exist).

Songs: the rekordbox sampler's House1 drum loop (~/Music/rekordbox/Sampler/GROOVE CIRCUIT/PRESET/
4-Floor Breaks Kit), resampled to exactly one bar at 126 BPM, plus synthesized bass, chords, lead,
riser and snare roll, arranged into a known structure. Every boundary is known to the sample.

    python -m tests.fixtures          # build everything (a few seconds; ffmpeg needed)
"""
from __future__ import annotations

import os
import subprocess
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

import numpy as np
import soundfile as sf

SR = 44100
BPM = 126.0
BAR = int(round(240 * SR / BPM))          # 84000 samples: exactly one bar
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
LIB = os.path.join(DATA, "DJ Songs")       # the test "DJ Songs" folder
OUTSIDE = os.path.join(DATA, "Elsewhere")  # a folder Pad Four must never write for
SAMPLER = os.path.expanduser("~/Music/rekordbox/Sampler/GROOVE CIRCUIT/PRESET/4-Floor Breaks Kit/House1.wav")

# Am - F - C - G, one chord per bar
CHORDS = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def _env(n, a=0.005, r=0.2):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / r)


def drum_bar(bar=BAR) -> np.ndarray:
    """House1 resampled to exactly `bar` samples + a synthetic kick on every beat (4-on-the-floor)."""
    import librosa
    if os.path.exists(SAMPLER):
        y, sr = sf.read(SAMPLER, always_2d=True)
    else:                                     # no rekordbox on this machine: hats and claps from noise
        r, y = np.random.default_rng(1), np.zeros((bar, 1))
        for b in range(4):
            h = b * bar // 4 + bar // 8
            y[h:h + 2000, 0] += .5 * r.standard_normal(2000) * np.exp(-np.arange(2000) / 600)
            if b % 2:
                c = b * bar // 4
                y[c:c + 5000, 0] += .6 * r.standard_normal(5000) * np.exp(-np.arange(5000) / 1700)
    y = y.mean(1)
    y = librosa.resample(y, orig_sr=len(y), target_sr=bar)[:bar]     # length -> exactly one bar
    y = np.pad(y, (0, bar - len(y)))
    n = int(0.25 * SR)
    t = np.arange(n) / SR
    kick = np.sin(2 * np.pi * (45 * t + 80 * 0.04 * (1 - np.exp(-t / 0.04)))) * np.exp(-t / 0.12)
    out = 0.6 * y / (np.abs(y).max() + 1e-9)
    for b in range(4):
        s = b * bar // 4
        out[s:s + n] += 0.8 * kick[:bar - s]
    return out


def bass_bar(k, bar=BAR):
    out = np.zeros(bar)
    f = hz(CHORDS[k % 4][0] - 24)
    n = bar // 8
    t = np.arange(n) / SR
    note = np.sign(np.sin(2 * np.pi * f * t)) * 0.5 + np.sin(2 * np.pi * f * t)
    for e in range(1, 8, 2):                 # off-beat 8ths
        out[e * n:(e + 1) * n] += 0.35 * note * _env(n, 0.003, 0.08)
    return out


def chord_bar(k, bar=BAR, level=0.12):
    t = np.arange(bar) / SR
    x = sum(np.sin(2 * np.pi * hz(m) * t) + 0.3 * np.sin(4 * np.pi * hz(m) * t) for m in CHORDS[k % 4])
    att = np.minimum(1, t / 0.05) * np.minimum(1, (bar / SR - t) / 0.05)
    return level * x * att


def lead_bar(k, bar=BAR):
    out = np.zeros(bar)
    n = bar // 16
    t = np.arange(n) / SR
    notes = [m + 12 for m in CHORDS[k % 4]] + [CHORDS[k % 4][0] + 24]
    for s in range(16):
        f = hz(notes[s % 4])
        out[s * n:(s + 1) * n] += 0.12 * np.sign(np.sin(2 * np.pi * f * t)) * _env(n, 0.002, 0.06)
    return out


def riser_bar(i, nbars, bar=BAR, rng=None):
    """Bar i of an nbars build: rising high-passed noise + accelerating snare roll (no kick, no bass,
    as in real builds)."""
    from scipy.signal import butter, sosfilt
    rng = rng or np.random.default_rng(i)
    t = (np.arange(bar) / SR + i * bar / SR) / (nbars * bar / SR)
    noise = rng.standard_normal(bar) * (0.02 + 0.25 * t)
    out = noise.copy()
    hits = 4 * 2 ** min(3, i * 4 // nbars)  # 4, 8, 16, 32 hits per bar
    n = bar // hits
    for h in range(hits):
        out[h * n:h * n + n // 2] += rng.standard_normal(n // 2) * 0.3 * _env(n // 2, 0.001, 0.03)
    cut = 400 + 3000 * t[0]                  # the filter opens as the build rises
    return sosfilt(butter(4, cut, "highpass", fs=SR, output="sos"), out)


_VOICE = None


def voice_bar(k, bar=BAR):
    """Bar k of a spoken "vocal" (macOS `say`, no music): a real voice, so the vocal stem gets it."""
    global _VOICE
    if _VOICE is None:
        import librosa
        raw = os.path.join(DATA, "raw")
        os.makedirs(raw, exist_ok=True)
        f = os.path.join(raw, "voice.aiff")
        if not os.path.exists(f):
            text = ("Tonight we are going higher, hands up to the sky, feel the music moving through you, "
                    "never let it go, we are the lights of the city, shining all night long. ") * 6
            subprocess.run(["say", "-r", "170", "-o", f, text], check=True)
        y, _ = librosa.load(f, sr=SR, mono=True)
        y, _ = librosa.effects.trim(y, top_db=40)
        _VOICE = 0.9 * y / np.abs(y).max()
    x = _VOICE[(k * bar) % max(1, len(_VOICE) - bar):][:bar]
    return np.pad(x, (0, bar - len(x)))


PARTS = {
    "intro": lambda k: drum_bar(),
    "groove": lambda k: drum_bar() + bass_bar(k) + chord_bar(k),
    "break": lambda k: chord_bar(k, level=0.25),
    "drop": lambda k: drum_bar() + bass_bar(k) + chord_bar(k) + lead_bar(k),
    "outro": lambda k: drum_bar() + 0.5 * bass_bar(k),
    "pickup": lambda k: 0.5 * drum_bar(),
    "acapella": lambda k: 0.9 * voice_bar(k),
    "vbreak": lambda k: chord_bar(k, level=0.18) + 0.9 * voice_bar(k),
}


@dataclass
class Song:
    name: str
    parts: list                      # [(part, bars)]; "build" handled specially
    lead_silence: float = 0.0        # seconds of silence before bar 1
    fade_bars: int = 0               # fade the last N bars to silence
    tempo_change_at: int | None = None   # bar where the tempo jumps to 140 BPM
    boundaries: list = field(default_factory=list)   # filled: section start bars (ground truth)

    def render(self) -> np.ndarray:
        bars, k = [], 0
        self.boundaries = []
        for part, n in self.parts:
            self.boundaries.append(k)
            for i in range(n):
                if part == "build":
                    x = chord_bar(k, level=0.2) + riser_bar(i, n)
                else:
                    x = PARTS[part](k)
                if self.tempo_change_at is not None and k >= self.tempo_change_at:
                    import librosa
                    x = librosa.resample(x, orig_sr=BAR, target_sr=int(240 * SR / 140))
                bars.append(x)
                k += 1
        y = np.concatenate(bars)
        if self.fade_bars:
            n = self.fade_bars * BAR
            y[-n:] *= np.linspace(1, 0, n) ** 2
        y = np.r_[np.zeros(int(self.lead_silence * SR)), y, np.zeros(SR // 2)]
        return 0.8 * y / np.abs(y).max()


MAIN = [("intro", 16), ("groove", 16), ("break", 8), ("build", 8), ("drop", 16), ("outro", 8)]
SONGS = {
    "Synth Main": Song("Synth Main", MAIN),
    "Synth Odd Phrases": Song("Synth Odd Phrases",
                              [("intro", 8), ("groove", 24), ("break", 12), ("build", 4), ("drop", 20), ("outro", 8)]),
    "Synth Pickup": Song("Synth Pickup", [("pickup", 4)] + MAIN),
    "Synth Fade": Song("Synth Fade", [("intro", 16), ("groove", 16), ("break", 8), ("build", 8), ("drop", 32)],
                       fade_bars=12),
    "Synth Silence Start": Song("Synth Silence Start", MAIN, lead_silence=5.0),
    "Synth Tempo Change": Song("Synth Tempo Change", MAIN, tempo_change_at=40),
    # a voice from bar 32 to 48 (4 bars alone, then over chords), the drop and the grooves instrumental
    "Synth Vocal": Song("Synth Vocal", [("intro", 16), ("groove", 16), ("acapella", 4), ("vbreak", 12), ("build", 8),
                                        ("drop", 24), ("outro", 8)]),
}

# format / name variants of "Synth Main" (HANDOFF 4.3)
FORMATS = {
    "fmt 320.mp3": ["-c:a", "libmp3lame", "-b:a", "320k"],
    "fmt low 64k.mp3": ["-c:a", "libmp3lame", "-b:a", "64k"],
    "fmt 48k.wav": ["-ar", "48000"],
    "fmt mono.wav": ["-ac", "1"],
    "fmt.aiff": [],
    "fmt.flac": [],
    "fmt aac.m4a": ["-c:a", "aac", "-b:a", "192k"],
    "fmt alac.m4a": ["-c:a", "alac"],
}
NAMES = [
    "Café Déjà Vu – Über (Original Mix).mp3",
    "Ελληνικά Σπίτι 🎧 Mix.mp3",
    "Rock & Roll #1 (DJ's Edit)  double  space.mp3",
    "Na" + "a" * 150 + "me Very Long.mp3",
]


def location(path: str) -> str:
    return "file://localhost" + urllib.parse.quote(path, safe="/()!$&'*+,;=:@~")


def build(force: bool = False) -> dict:
    """Create tests/data (if missing). Returns {name: info} with paths and ground truth."""
    os.makedirs(LIB, exist_ok=True)
    os.makedirs(OUTSIDE, exist_ok=True)
    info = {}

    def wav(path, y, sr=SR):
        if force or not os.path.exists(path):
            sf.write(path, y, sr, subtype="PCM_16")

    def enc(src, dst, args):
        if force or not os.path.exists(dst):
            subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", src, *args, dst], check=True)

    raw = os.path.join(DATA, "raw")
    os.makedirs(raw, exist_ok=True)
    for name, song in SONGS.items():
        y = song.render()
        src = os.path.join(raw, name + ".wav")
        wav(src, y)
        dst = os.path.join(LIB, name + ".mp3")
        enc(src, dst, ["-c:a", "libmp3lame", "-b:a", "256k", "-id3v2_version", "3", "-metadata", f"title={name}"])
        bpm = BPM
        info[name] = dict(path=dst, bpm=bpm, inizio=song.lead_silence, boundaries=song.boundaries,
                          n_bars=sum(n for _, n in song.parts), fade_bars=song.fade_bars,
                          tempo_change_at=song.tempo_change_at)
    main_src = os.path.join(raw, "Synth Main.wav")
    for fname, args in FORMATS.items():
        dst = os.path.join(LIB, "Formats", fname)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        enc(main_src, dst, args)
        info[fname] = dict(info["Synth Main"], path=dst)
    # mp3 with embedded cover art
    art = os.path.join(raw, "art.png")
    if not os.path.exists(art):
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                        "color=c=red:s=300x300", "-frames:v", "1", art], check=True)
    dst = os.path.join(LIB, "Formats", "fmt with art.mp3")
    if force or not os.path.exists(dst + ".ok"):
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", main_src, "-i", art, "-map", "0:a",
                        "-map", "1:v", "-c:a", "libmp3lame", "-b:a", "192k", "-c:v", "png", "-id3v2_version", "3",
                        "-disposition:v", "attached_pic", dst], check=True)
        open(dst + ".ok", "w").close()
    info["fmt with art.mp3"] = dict(info["Synth Main"], path=dst)
    for fname in NAMES:
        dst = os.path.join(LIB, "Names", fname)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        enc(main_src, dst, ["-c:a", "libmp3lame", "-b:a", "192k"])
        info[fname] = dict(info["Synth Main"], path=dst)

    # not music / edge lengths
    rng = np.random.default_rng(0)
    speech = os.path.join(LIB, "Edge", "Voice Memo.m4a")
    os.makedirs(os.path.dirname(speech), exist_ok=True)
    if force or not os.path.exists(speech):
        text = ("Hello, this is a voice memo about the set on Saturday. Remember to bring the controller, "
                "the headphones and the spare cable. We start at nine and play until midnight. ") * 14
        aiff = os.path.join(raw, "speech.aiff")
        subprocess.run(["say", "-o", aiff, text], check=True)
        enc(aiff, speech, ["-c:a", "aac", "-b:a", "128k"])
    info["Voice Memo.m4a"] = dict(path=speech, bpm=120.0, inizio=0.1)
    noise = os.path.join(LIB, "Edge", "White Noise.wav")
    wav(noise, 0.2 * rng.standard_normal(SR * 90))
    info["White Noise.wav"] = dict(path=noise, bpm=128.0, inizio=0.0)
    pad = os.path.join(LIB, "Edge", "Ambient Pad.wav")
    # beatless: chords change at irregular times (3-6 s) with slow swells, no drums
    seg, k = [], 0
    while sum(len(x) for x in seg) < 90 * SR:
        n = int(rng.uniform(3, 6) * SR)
        x = chord_bar(k, bar=n, level=0.2) * np.sin(np.linspace(0, np.pi, n)) ** 2
        seg.append(x)
        k += 1
    wav(pad, 0.8 * np.concatenate(seg))
    info["Ambient Pad.wav"] = dict(path=pad, bpm=BPM, inizio=0.0)
    short = os.path.join(LIB, "Edge", "Short Loop.wav")
    wav(short, np.tile(drum_bar(), 8))
    info["Short Loop.wav"] = dict(path=short, bpm=BPM, inizio=0.0)
    longf = os.path.join(LIB, "Edge", "DJ Mix 16min.mp3")
    if force or not os.path.exists(longf):
        tmp = os.path.join(raw, "long.wav")
        sf.write(tmp, np.tile(drum_bar(), int(16 * 60 * SR / BAR) + 1), SR, subtype="PCM_16")
        enc(tmp, longf, ["-ac", "1", "-c:a", "libmp3lame", "-b:a", "64k"])
        os.remove(tmp)
    info["DJ Mix 16min.mp3"] = dict(path=longf, bpm=BPM, inizio=0.0)
    corrupt = os.path.join(LIB, "Edge", "Corrupt.mp3")
    if not os.path.exists(corrupt):
        with open(corrupt, "wb") as f:
            f.write(b"ID3\x03\x00\x00\x00\x00\x00\x00" + bytes(rng.integers(0, 255, 50000, dtype=np.uint8)))
    info["Corrupt.mp3"] = dict(path=corrupt, bpm=BPM, inizio=0.0)
    out = os.path.join(OUTSIDE, "Outside Track.mp3")
    enc(main_src, out, ["-c:a", "libmp3lame", "-b:a", "192k"])
    info["Outside Track.mp3"] = dict(info["Synth Main"], path=out)
    return info


def collection_xml(info: dict, path: str, include=None, user_marks=None, extra_attrs=None, tempos=None,
                   playlists=None) -> str:
    """A rekordbox-style collection export for the given fixture tracks.
    user_marks: {name: [POSITION_MARK attr dicts]}; tempos: {name: [TEMPO attr dicts]} overrides;
    playlists: {playlist name: [track names]}."""
    root = ET.Element("DJ_PLAYLISTS", Version="1.0.0")
    ET.SubElement(root, "PRODUCT", Name="rekordbox", Version="7.2.8", Company="AlphaTheta")
    names = [n for n in info if include is None or n in include]
    coll = ET.SubElement(root, "COLLECTION", Entries=str(len(names)))
    ids = {}
    for i, n in enumerate(names, start=1):
        d = info[n]
        ids[n] = str(1000 + i)
        attrs = dict(TrackID=ids[n], Name=f"Title of {n}", Artist="Test Artist", Composer="", Album="Tests",
                     Grouping="", Genre="House", Kind="MP3 File", Size="1", TotalTime="140", DiscNumber="0",
                     TrackNumber="0", Year="2026", AverageBpm=f"{d['bpm']:.2f}", DateAdded="2026-12-11",
                     BitRate="320", SampleRate="44100", Comments="my comment", PlayCount="3", Rating="204",
                     Location=location(d["path"]), Remixer="", Tonality="Am", Label="Test Label", Mix="",
                     Colour="0xFF007F")
        attrs.update((extra_attrs or {}).get(n, {}))
        tr = ET.SubElement(coll, "TRACK", **attrs)
        for t in (tempos or {}).get(n, [dict(Inizio=f"{d['inizio']:.3f}", Bpm=f"{d['bpm']:.2f}", Metro="4/4",
                                             Battito="1")]):
            ET.SubElement(tr, "TEMPO", **t)
        for m in (user_marks or {}).get(n, []):
            ET.SubElement(tr, "POSITION_MARK", **m)
    pl = ET.SubElement(root, "PLAYLISTS")
    top = ET.SubElement(pl, "NODE", Type="0", Name="ROOT", Count=str(len(playlists or {})))
    for pname, tracks in (playlists or {}).items():
        node = ET.SubElement(top, "NODE", Name=pname, Type="1", KeyType="0", Entries=str(len(tracks)))
        for n in tracks:
            ET.SubElement(node, "TRACK", Key=ids[n])
    ET.indent(root)
    ET.ElementTree(root).write(path, encoding="UTF-8", xml_declaration=True)
    return path


if __name__ == "__main__":
    import json
    i = build()
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "path"} for k, v in i.items()}, indent=1)[:2000])
