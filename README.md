# Pad Four

Sets hot cues for rekordbox so every track has the same pads. You choose the layout (Pad layout); it starts as
1 Intro, 2-3 best moments, 4 Drop 1, 5 Outro, 6-7 free, 8 Drop 2. Made from TrackSense 0.8.1, which stays untouched in its own folder.

**Make the app:** double-click `Build Pad Four.command`. It ends with a self-check, then shows `dist/Pad Four.app`.
Needs Apple's command line tools and uv (this Mac's TrackSense was set up with uv).

- `padfour/page.html` the screen · `padfour/server.py` its local server · `padfour/workflow.py` a run
- `padfour/finder.py` finds the rekordbox export and music folders · `padfour/presets.py` pad layouts
- `padfour/brand.py` name, version, where data lives (Library/Application Support/Pad Four)
- `mac/` window and icon · `requirements.lock` exact libraries · `LICENSES.md` what must be credited

Different from TrackSense: no genre model (non-commercial licence), working files deleted after each track,
models stay loaded between tracks, Stop button, a cut-off run carries on, no silent switch to weaker analysis.

Cues that TrackSense set count as *yours* here, so they are kept, not replaced.

Tests: `PADFOUR_DEV=1 python -m pytest tests -q`

## Before selling
1. Written yes from the All-In-One author about the models (LICENSES.md).
2. A name nobody else in music uses (a small GitHub project is called PadFour).
3. 50 real tracks across genres, checked by ear.
4. Apple Developer account ($99 a year) to sign it, so it opens without a warning.
5. Free limit, payment and licence keys: not built yet.
