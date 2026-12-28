"""Pure-PyTorch stand-ins for the legacy NATTEN ops allin1 imports
(natten1dqkrpb, natten1dav, natten2dqkrpb, natten2dav; removed in NATTEN >= 0.17).

Semantics follow NATTEN 0.14/0.15: each query attends to `kernel_size` keys spaced by `dilation`;
near the edges the window is shifted (not zero-padded) so it stays inside the sequence and inside
the query's dilation group, and the relative-position bias index shifts with it.

Works on any device (CPU, CUDA, MPS): just index gathers + einsum.
"""
from __future__ import annotations

import functools
import sys
import types

import torch


def _window_start(i: int, n: int, k: int, d: int) -> int:
    ns = k // 2
    if d <= 1:
        return max(i - ns, 0) + (i + ns >= n) * (n - i - ns - 1)
    if i - ns * d < 0:
        return i % d
    if i + ns * d >= n:
        imodd = i % d
        a = (n // d) * d
        b = n - a
        if imodd < b:
            return n - b + imodd - 2 * ns * d
        return a + imodd - k * d
    return i - ns * d


def _pb_start(i: int, n: int, k: int, d: int) -> int:
    ns = k // 2
    if d <= 1:
        return ns + (i < ns) * (ns - i) + (i + ns >= n) * (n - i - 1 - ns)
    if i - ns * d < 0:
        return k - 1 - (i // d)
    if i + ns * d >= n:
        return (n - i - 1) // d
    return ns


@functools.lru_cache(maxsize=256)
def _indices(n: int, k: int, d: int):
    """(n, k) key indices and (n, k) bias indices into an rpb axis of length 2k-1."""
    if n < k * d:
        raise ValueError(f"sequence length {n} < kernel_size*dilation {k * d}")
    idx = [[_window_start(i, n, k, d) + j * d for j in range(k)] for i in range(n)]
    pb = [[_pb_start(i, n, k, d) + j for j in range(k)] for i in range(n)]
    return torch.tensor(idx), torch.tensor(pb)


def _idx(n, k, d, device):
    idx, pb = _indices(n, k, d)
    return idx.to(device), pb.to(device)


# ----------------------------------------------------------------------------- 1D
# q, k, v: (B, heads, L, D); attn: (B, heads, L, K); rpb: (heads, 2K-1)

def natten1dqkrpb(query, key, rpb, kernel_size, dilation):
    L = query.shape[2]
    idx, pb = _idx(L, kernel_size, dilation, query.device)
    kn = key[:, :, idx]                                       # (B, h, L, K, D)
    attn = torch.einsum("bhld,bhlkd->bhlk", query, kn)
    if rpb is not None:
        attn = attn + rpb[:, pb].unsqueeze(0)                 # (1, h, L, K)
    return attn


def natten1dav(attn, value, kernel_size, dilation):
    L = value.shape[2]
    idx, _ = _idx(L, kernel_size, dilation, value.device)
    vn = value[:, :, idx]                                     # (B, h, L, K, D)
    return torch.einsum("bhlk,bhlkd->bhld", attn, vn)


# ----------------------------------------------------------------------------- 2D
# q, k, v: (B, heads, H, W, D); attn: (B, heads, H, W, K*K); rpb: (heads, 2K-1, 2K-1)

def _idx2d(H, W, k, d, device):
    ih, ph = _idx(H, k, d, device)                            # (H, K)
    iw, pw = _idx(W, k, d, device)                            # (W, K)
    # flat key index (H, W, K, K) -> (H, W, K*K), row-major over (ki, kj) like NATTEN
    flat = (ih[:, None, :, None] * W + iw[None, :, None, :]).reshape(H, W, k * k)
    return flat, ph, pw


def natten2dqkrpb(query, key, rpb, kernel_size, dilation):
    B, h, H, W, D = query.shape
    flat, ph, pw = _idx2d(H, W, kernel_size, dilation, query.device)
    kn = key.reshape(B, h, H * W, D)[:, :, flat]              # (B, h, H, W, K*K, D)
    attn = torch.einsum("bhxyd,bhxykd->bhxyk", query, kn)
    if rpb is not None:
        bias = rpb[:, ph[:, None, :, None], pw[None, :, None, :]]   # (h, H, W, K, K)
        attn = attn + bias.reshape(h, H, W, -1).unsqueeze(0)
    return attn


def natten2dav(attn, value, kernel_size, dilation):
    B, h, H, W, D = value.shape
    flat, _, _ = _idx2d(H, W, kernel_size, dilation, value.device)
    vn = value.reshape(B, h, H * W, D)[:, :, flat]            # (B, h, H, W, K*K, D)
    return torch.einsum("bhxyk,bhxykd->bhxyd", attn, vn)


def install():
    """Make `from natten.functional import natten1dav, ...` resolve to these functions."""
    try:
        import natten.functional as nf
    except Exception:                                         # natten not installed / broken
        pkg = sys.modules.setdefault("natten", types.ModuleType("natten"))
        nf = types.ModuleType("natten.functional")
        pkg.functional = nf
        sys.modules["natten.functional"] = nf
    for f in (natten1dqkrpb, natten1dav, natten2dqkrpb, natten2dav):
        setattr(nf, f.__name__, f)
