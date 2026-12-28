# Open-source parts inside this app

| Part | Licence |
|---|---|
| Python | PSF |
| NumPy, SciPy, scikit-learn, librosa, numba, llvmlite, joblib and small helpers | BSD, MIT, ISC or Apache 2.0 |
| FFmpeg 7.1, audio parts only, run as a separate program | LGPL 2.1 or later. Source: github.com/FFmpeg/FFmpeg, tag n7.1. Built with the options listed below |
| libsndfile and soxr, loaded as separate library files you may replace | LGPL 2.1 or later. Source: github.com/libsndfile/libsndfile, github.com/dofuuz/python-soxr |
| certifi's list of certificates | MPL 2.0 |
| Mona Sans typeface, © 2022 The Mona Sans Project Authors | SIL Open Font License 1.1 |

The song analysis itself is Arsis's own work. No AI models are included.

FFmpeg options: --disable-everything --disable-autodetect --disable-network, with only the mp3, wav, aiff, flac,
mov and aac readers, their decoders, and plain PCM output. The full line is available on request.

The complete licence texts follow in CREDITS.txt inside the app.
