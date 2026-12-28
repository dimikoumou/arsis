# Arsis

Sets hot cues for rekordbox so every track has the same pads. You choose the layout (Pad layout); it starts as
1 Intro, 2-3 best moments, 4 Drop 1, 5 Outro, 6-7 free, 8 Drop 2. Made from TrackSense 0.8.1, which stays untouched in its own folder.

**Make the app:** double-click `Build Arsis.command`. It ends with a self-check, then shows `dist/Arsis.app`.
The app then runs the code in this folder: after a change to `arsis/`, open it again (or click its icon) and it is there.
Build again only when `mac/` or `requirements.lock` changes. For a copy to give away: `ARSIS_RELEASE=1 "./Build Arsis.command"`.
Needs Apple's command line tools and uv (this Mac's TrackSense was set up with uv).

- `arsis/page.html` the screen · `arsis/server.py` its local server · `arsis/workflow.py` a run
- `arsis/finder.py` finds the rekordbox export and music folders · `arsis/presets.py` pad layouts
- `arsis/brand.py` name, version, where data lives (Library/Application Support/Arsis)
- `mac/` window and icon · `requirements.lock` exact libraries · `LICENSES.md` what must be credited

Different from TrackSense: no genre model (non-commercial licence), working files deleted after each track,
models stay loaded between tracks, Stop button, a cut-off run carries on, no silent switch to weaker analysis.

Cues that TrackSense set on this Mac (its ledger in Music/TrackSense) are treated as our own and replaced; cues changed by hand since stay yours.

Tests: `ARSIS_DEV=1 python -m pytest tests -q`

## Before selling
1. Written yes from the All-In-One author about the models (LICENSES.md).
2. A proper trademark check of "Arsis" (a metal band has the name; no DJ software found in a quick search).
3. 50 real tracks across genres, checked by ear.
4. Apple Developer account ($99 a year) to sign it, so it opens without a warning.
5. Free limit, payment and licence keys: not built yet.
