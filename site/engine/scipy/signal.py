import numpy as np


def butter(n, wc, btype="low", fs=2.0, output="sos"):
    return n, np.atleast_1d(np.asarray(wc, float)), fs


def sosfiltfilt(f, y):
    """Forwards and backwards = the filter's gain squared and no delay, so it is done in one go on the spectrum."""
    n, wc, fs = f
    y = np.asarray(y, float)
    pad = min(int(fs / 4), len(y) - 1)
    x = np.r_[2 * y[0] - y[pad:0:-1], y, 2 * y[-1] - y[-2:-pad - 2:-1]]
    size = 1
    while size < len(x) + pad:
        size *= 2
    size = min(k for k in (size, size // 4 * 3, size // 8 * 5) if k >= len(x) + pad)
    t, c = np.tan(np.minimum(np.pi * np.fft.rfftfreq(size), np.pi / 2 - 1e-9)), np.tan(np.pi * wc / fs)
    if len(c) == 1:
        w = t / c[0]
    else:
        w = np.empty_like(t)
        w[0], w[1:] = 1e9, (t[1:] ** 2 - c[0] * c[1]) / (t[1:] * (c[1] - c[0]))
    X = np.fft.rfft(x, size)
    X /= 1 + np.minimum(np.abs(w), 1e30) ** (2 * n)
    return np.fft.irfft(X, size)[pad:pad + len(y)]


def find_peaks(x, height, distance):
    k = np.nonzero((x[1:-1] > x[:-2]) & (x[1:-1] >= x[2:]) & (x[1:-1] >= height))[0] + 1
    keep = np.ones(len(k), bool)
    for i in np.argsort(x[k])[::-1]:                     # the highest first; closer, lower ones go
        if keep[i]:
            j = i - 1
            while j >= 0 and k[i] - k[j] < distance:
                keep[j], j = False, j - 1
            j = i + 1
            while j < len(k) and k[j] - k[i] < distance:
                keep[j], j = False, j + 1
    return k[keep], {}
