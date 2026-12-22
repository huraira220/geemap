"""Multivariate bias correction (MBCn, Cannon 2018) of daily tasmax, tasmin, pr.

Everything works on numpy arrays shaped (time, cell) for the Pakistan land
cells, vectorised over cells.

Steps, for each calendar month (pooled over years):
1. Univariate QDM (Cannon et al. 2015): additive for temperature,
   multiplicative for precipitation. Keeps each variable's projected change.
2. MBCn: iterate random orthogonal rotations of the standardised variables,
   applying QDM in the rotated space, so the model's joint distribution
   (e.g. hot-and-dry co-occurrence) is moved toward ERA5's.
3. Final shuffle: the QDM values of each variable are reordered by the ranks
   of the MBCn result, keeping QDM marginals and MBCn dependence.

The historical run and every future block (all SSPs) are corrected together
in one pass per month: the calibration trajectory in MBCn does not depend on
the projection, so the expensive sorting is shared.

Reference: Cannon, A.J. (2018) Clim. Dyn. 50, 31-49, doi:10.1007/s00382-017-3580-6
"""
import numpy as np

from . import config as C

VARS = ["tasmax", "tasmin", "pr"]
IS_RATIO = {"tasmax": False, "tasmin": False, "pr": True}


# ---------------------------------------------------------------------------
# helpers: samples along axis 1, cells along axis 0
# ---------------------------------------------------------------------------
def _rank_order(x):
    """Integer ranks (0..n-1) along axis 1 with a single argsort."""
    idx = np.argsort(x, axis=1)
    r = np.empty_like(idx)
    np.put_along_axis(r, idx, np.arange(x.shape[1])[None, :], axis=1)
    return r


def _quantile_sorted(xs, tau):
    """Linear-interpolated quantiles of pre-sorted xs (C, n) at tau (C, m)."""
    n = xs.shape[1]
    pos = tau * (n - 1)
    lo = np.floor(pos).astype(np.int64)
    hi = np.minimum(lo + 1, n - 1)
    w = (pos - lo).astype(xs.dtype)
    return np.take_along_axis(xs, lo, 1) * (1 - w) + np.take_along_axis(xs, hi, 1) * w


def _qdm_sorted(os_, hs, p, ratio=False, trace=C.PR_TRACE):
    """QDM with pre-sorted obs (os_) and model calibration (hs)."""
    n = p.shape[1]
    tau = (_rank_order(p) + 1.0) / (n + 1.0)
    qo = _quantile_sorted(os_, tau)
    qh = _quantile_sorted(hs, tau)
    if ratio:
        r = qo / np.maximum(qh, 1e-12)
        r = np.where(qh < 10 * trace, np.minimum(r, 2.0), r)   # avoid blow-ups near zero
        return p * r
    return p + (qo - qh)


def qdm(o, h, p, ratio=False):
    return _qdm_sorted(np.sort(o, axis=1), np.sort(h, axis=1), p, ratio)


def _jitter(x, rng, trace=C.PR_TRACE):
    """Replace (near-)zero precipitation with small random values so ranks are untied."""
    x = x.copy()
    m = x < trace
    x[m] = rng.uniform(trace * 1e-3, trace, size=int(m.sum())).astype(x.dtype)
    return x


def _random_rotation(k, rng):
    q, r = np.linalg.qr(rng.normal(size=(k, k)))
    return (q * np.sign(np.diag(r))).astype("float32")


def _shuffle(vals, order_src):
    """Reorder each variable's values (C, n, K) to follow the ranks of order_src."""
    out = np.empty_like(vals)
    for k in range(vals.shape[2]):
        srt = np.sort(vals[..., k], axis=1)
        out[..., k] = np.take_along_axis(srt, _rank_order(order_src[..., k]), 1)
    return out


def mbcn(o, h, ps, ratio_flags, iterations=C.MBCN_ITERATIONS, rng=None):
    """MBCn. o, h: (C, n, K). ps: list of projection arrays (C, n_i, K).
    Returns (h_corrected, [p_corrected ...])."""
    rng = rng or np.random.default_rng(C.RANDOM_SEED)
    K = o.shape[2]
    # 1. univariate QDM
    o_s = np.sort(o, axis=1)
    h_s = np.sort(h, axis=1)
    h_q = np.stack([_qdm_sorted(o_s[..., k], h_s[..., k], h[..., k], ratio_flags[k]) for k in range(K)], -1)
    p_q = [np.stack([_qdm_sorted(o_s[..., k], h_s[..., k], p[..., k], ratio_flags[k]) for k in range(K)], -1)
           for p in ps]

    # 2. standardise (projections scaled with calibration stats, as in MBC::MBCn)
    mo, so = o.mean(1, keepdims=True), o.std(1, keepdims=True) + 1e-6
    mh, sh = h.mean(1, keepdims=True), h.std(1, keepdims=True) + 1e-6
    oz = (o - mo) / so
    hz = (h - mh) / sh
    pz = [(p - mh) / sh for p in ps]

    for _ in range(iterations):
        R = _random_rotation(K, rng)
        orr, hr = oz @ R, hz @ R
        prs = [x @ R for x in pz]
        h_new = np.empty_like(hr)
        p_new = [np.empty_like(x) for x in prs]
        for k in range(K):
            os_k = np.sort(orr[..., k], axis=1)
            hs_k = np.sort(hr[..., k], axis=1)
            h_new[..., k] = _qdm_sorted(os_k, hs_k, hr[..., k])
            for x, xn in zip(prs, p_new):
                xn[..., k] = _qdm_sorted(os_k, hs_k, x[..., k])
        hz = h_new @ R.T
        pz = [x @ R.T for x in p_new]

    # 3. reorder univariate QDM values by MBCn ranks
    return _shuffle(h_q, hz), [_shuffle(a, b) for a, b in zip(p_q, pz)]


# ---------------------------------------------------------------------------
# driver
# ---------------------------------------------------------------------------
def _finalise(x):
    """x: dict var -> (T, C). Dry days to zero, keep tasmax >= tasmin."""
    x["pr"] = np.where(x["pr"] < C.PR_TRACE, 0.0, x["pr"]).astype("float32")
    tx, tn = x["tasmax"], x["tasmin"]
    swap = tx < tn
    x["tasmax"] = np.where(swap, tn, tx).astype("float32")
    x["tasmin"] = np.where(swap, tx, tn).astype("float32")
    return x


def bias_correct(ref, ref_time, hist, hist_time, futs=None, method="mbcn",
                 blocks=None, seed=C.RANDOM_SEED, verbose=True, workers=None):
    """Bias-correct model data against a reference (ERA5-Land).

    ref, hist: dict var -> array (T, C) for the same cells.
    futs: dict name -> (data_dict, time_dict) for each scenario.
    *_time: dict with integer arrays 'year' and 'month' of length T.
    method: 'mbcn' (default) or 'qdm' (univariate only).
    workers: months processed in parallel (default 2; each needs ~1.5 GB RAM. Use 4 on Kaggle/Colab Pro).
    Returns (hist_bc, {name: fut_bc}) as dicts var -> (T, C).
    """
    import os
    import time as _time
    from concurrent.futures import ThreadPoolExecutor
    blocks = blocks or C.BC_BLOCKS
    futs = futs or {}
    flags = [IS_RATIO[v] for v in VARS]
    hist_bc = {v: np.full(hist[v].shape, np.nan, "float32") for v in VARS}
    fut_bc = {s: {v: np.full(d[v].shape, np.nan, "float32") for v in VARS} for s, (d, _) in futs.items()}

    def stack(d, idx, rng):
        arrs = []
        for v in VARS:
            a = d[v][idx].T.astype("float32")        # (C, n)
            if v == "pr":
                a = _jitter(a, rng)
            arrs.append(a)
        return np.stack(arrs, axis=-1)                # (C, n, K)

    def put(dst, idx, arr):
        for k, v in enumerate(VARS):
            dst[v][idx] = arr[..., k].T

    def do_month(m):
        t0 = _time.time()
        rng = np.random.default_rng(seed + m)          # reproducible regardless of thread order
        io = ref_time["month"] == m
        ih = hist_time["month"] == m
        o, h = stack(ref, io, rng), stack(hist, ih, rng)
        targets = []                                   # (dst dict, index, data)
        for s, (d, tt) in futs.items():
            for y0, y1 in blocks:
                ib = (tt["month"] == m) & (tt["year"] >= y0) & (tt["year"] <= y1)
                if ib.any():
                    targets.append((fut_bc[s], ib, stack(d, ib, rng)))
        if method == "mbcn":
            hc, pcs = mbcn(o, h, [t[2] for t in targets], flags, rng=rng)
        else:
            o_s, h_s = np.sort(o, 1), np.sort(h, 1)
            q = lambda p: np.stack([_qdm_sorted(o_s[..., k], h_s[..., k], p[..., k], flags[k])
                                    for k in range(len(VARS))], -1)
            hc, pcs = q(h), [q(t[2]) for t in targets]
        put(hist_bc, ih, hc)                           # months never overlap, so threads are safe
        for (dst, idx, _), pc in zip(targets, pcs):
            put(dst, idx, pc)
        if verbose:
            print(f"    BC month {m:2d}: {_time.time() - t0:.0f}s", flush=True)

    # numpy sorting releases the GIL, so months run in parallel on all CPU cores
    workers = workers or min(2, os.cpu_count() or 1)
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(do_month, range(1, 13)))

    hist_bc = _finalise(hist_bc)
    fut_bc = {s: _finalise(d) for s, d in fut_bc.items()}
    return hist_bc, fut_bc
