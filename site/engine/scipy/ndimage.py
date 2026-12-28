import numpy as np


def _windows(x, size, mode):
    h = size // 2
    p = np.pad(x, [(0, 0)] * (x.ndim - 1) + [(h, h)], mode={"nearest": "edge", "reflect": "symmetric"}[mode])
    return np.lib.stride_tricks.sliding_window_view(p, size, axis=-1)


def median_filter(x, size, mode="reflect"):
    """Along one axis only: size is a number (1-D) or has a single entry above 1."""
    x = np.asarray(x)
    if x.ndim == 1:
        return np.partition(_windows(x, size, mode), size // 2, axis=-1)[..., size // 2]
    ax = int(np.argmax(size))
    n, v = size[ax], np.moveaxis(x, ax, -1)
    w = _windows(v, n, mode)
    out = np.empty_like(v)
    step = max(1, 4_000_000 // (n * v.shape[-1]))
    for i in range(0, len(v), step):
        out[i:i + step] = np.partition(w[i:i + step], n // 2, axis=-1)[..., n // 2]
    return np.moveaxis(out, -1, ax)


def uniform_filter1d(x, size, mode="reflect"):
    return _windows(np.asarray(x), size, mode).mean(axis=-1)
