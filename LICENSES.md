# Open-source parts inside this app

| Part | Licence |
|---|---|
| Python | PSF |
| PyTorch, NumPy, SciPy, scikit-learn, librosa, numba, joblib | BSD-style or ISC |
| Demucs (Meta) | MIT |
| All-In-One music structure analyzer (Taejun Kim, Juhan Nam) | MIT, see note |
| madmom, source code only | BSD. Its model files are non-commercial and are not included |
| FFmpeg, audio parts only, run as a separate program | LGPL 2.1 or later. Source: github.com/FFmpeg/FFmpeg, tag n7.1. Build options: "Build Pad Four.command" |
| lameenc, soxr, libsndfile | LGPL |
| Archivo typeface | SIL Open Font License 1.1 |

Note, before selling: the authors publish the All-In-One models as MIT, but another package lists them as
non-commercial. Get the author's written answer: github.com/mir-aidj/all-in-one/issues/41

This list covers the main parts. Before a public release, make the full list from requirements.lock.
