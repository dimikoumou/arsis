# Open-source parts inside this app

| Part | Licence |
|---|---|
| Python | PSF |
| NumPy, SciPy, scikit-learn, librosa, numba, llvmlite, joblib and small helpers | BSD, MIT, ISC or Apache 2.0 |
| FFmpeg 7.1, audio parts only, run as a separate program | LGPL 2.1 or later. Source: github.com/FFmpeg/FFmpeg, tag n7.1. Built with the options listed below |
| libsndfile and soxr, loaded as separate library files you may replace | LGPL 2.1 or later. Source: github.com/libsndfile/libsndfile, github.com/dofuuz/python-soxr |
| certifi's list of certificates | MPL 2.0 |
| Mona Sans typeface, © 2022 The Mona Sans Project Authors | SIL Open Font License 1.1 |
| three.js r170 (the 3D gear), © 2010-2024 three.js authors | MIT |

The song analysis itself is Arsis's own work. No AI models are included.

FFmpeg options: --disable-everything --disable-autodetect --disable-network, with only the mp3, wav, aiff, flac,
mov and aac readers, their decoders, and plain PCM output. The full line is available on request.

The complete licence texts follow in CREDITS.txt inside the app.


three.js

The MIT License

Copyright © 2010-2024 three.js authors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
