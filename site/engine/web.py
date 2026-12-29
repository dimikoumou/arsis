"""The app's engine behind the website: the same analysis, rules and rekordbox file, one song at a time.
The page decodes the audio; nothing leaves the browser."""
import functools
import json
import os

os.environ.setdefault("ARSIS_DATA", "/tmp/arsis")
os.environ.setdefault("ARSIS_LOGS", "/tmp/arsis")
import numpy as np  # noqa: E402

from arsis import analysis, pipeline, presets, rekordbox, safety  # noqa: E402
from arsis.brand import NAME  # noqa: E402

audio = {}
analysis.load_audio = lambda path, sr=analysis.SR: audio["y"]
pipeline.duration_of = lambda path: len(audio["y"]) / analysis.SR
pipeline.analyze = functools.partial(analysis.analyze, detect_key=False)
tracks, done = {}, {}


def _levels(y, n=600):
    import scipy.signal
    low = scipy.signal.sosfiltfilt(scipy.signal.butter(4, 150, "low", fs=analysis.SR), y)
    e = np.linspace(0, len(y), n + 1).astype(int)
    out = []
    for x in (y, low):
        r = np.sqrt(np.maximum(np.add.reduceat(np.square(x, dtype=float), e[:-1]) / np.diff(e), 0))
        out.append([int(v) for v in np.clip(r / (np.percentile(r, 98) + 1e-9) * 235, 0, 255)])
    return out


# On the record a song shows the same pads as the demo songs (site/songs/pack.py). The file for rekordbox keeps the app's own layout.
SHOW = ["Intro", "Build 1", "Build 2", "Drop 1", "Outro", "Break 1", "Break 2", "Drop 2"]


def _view(a, name, y):
    amp, low = _levels(y)
    pads = [dict(t=round(c.time, 3), name=c.name, label=c.label, pad=c.hot) for c in a.cues if c.hot is not None]
    return dict(name=name, duration=round(a.duration, 2), bpm=round(a.grid.bpm, 2) if a.grid else 0,
                sections=[dict(start=s.start, end=s.end, label=s.label) for s in a.sections], cues=pads, amp=amp,
                low=low, refused=a.refused or "", flags=a.flags)


def _hear(buf):
    y = np.frombuffer(buf.to_py() if hasattr(buf, "to_py") else buf, dtype=np.float32).copy()
    audio["y"] = y
    return y


def song(buf, name):
    """Any song, no rekordbox: the tempo and the first beat are worked out here, so they can be wrong."""
    y = _hear(buf)
    was, presets.PADS[:] = list(presets.PADS), SHOW
    try:
        a = pipeline.process(name, None, pipeline.Options(standalone=True), presets.resolve(None, None))
    except (safety.Skip, RuntimeError) as e:
        return json.dumps(dict(name=name, refused=str(e)))
    finally:
        presets.PADS[:] = was
    return json.dumps(_view(a, name, y))


def collection(xml, ledger="{}"):
    """Read rekordbox's export. ledger: the cues this page wrote before (kept in the browser)."""
    with open("/tmp/rb.xml", "w", encoding="utf-8") as f:
        f.write(xml)
    tracks.clear(), done.clear()
    tracks.update(rekordbox.read_tracks("/tmp/rb.xml"))
    rekordbox.apply_ledger(tracks, json.loads(ledger))
    return json.dumps([dict(path=p, file=os.path.basename(p), name=t.name or os.path.basename(p), artist=t.attrs.get("Artist", ""),
                            size=int(float(t.attrs.get("Size") or 0)), secs=float(t.attrs.get("TotalTime") or 0), problem=t.grid_problem) for p, t in tracks.items()])


def track(buf, path):
    y = _hear(buf)
    rb = tracks[path]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "ab").close()                              # the checks look for a file there; it stays empty
    try:
        a = pipeline.process(path, rb, pipeline.Options(), presets.resolve(None, None))
    except (safety.Skip, RuntimeError) as e:
        return json.dumps(dict(name=rb.name, path=path, refused=str(e)))
    v = _view(a, rb.name, y)
    if a.refused is None:
        done[path] = a
    v["cues"] += [dict(t=float(m["Start"]), name=m.get("Name") or "Yours", label="Groove", pad=int(m["Num"]), mine=True)
                  for m in rb.user_marks if int(m.get("Num", "-1")) >= 0]
    return json.dumps(dict(v, path=path))


def export():
    """-> the file for rekordbox, and the cues we put in it (so that a later visit knows them as ours)."""
    rekordbox.write_xml(list(done.values()), "/tmp/out.xml", existing=tracks, playlist=NAME)
    led = {p: sorted({tuple(x) for x in tracks[p].ledger} |
                     {(-1 if c.hot is None else c.hot, round(max(0.0, c.time), 3), rekordbox.marked(c.name)) for c in a.cues})
           for p, a in done.items()}
    with open("/tmp/out.xml", encoding="utf-8") as f:
        return json.dumps(dict(xml=f.read(), ledger=led, songs=len(done)))
