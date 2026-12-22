"""Heatwaves, SPEI drought and compound drought-heatwave (CDHW) metrics.

Works on numpy arrays (time, cell) on a 365-day calendar.

Definitions (all thresholds come from each dataset's own baseline (config.BASELINE)):
* Hot day: Tmax > calendar-day 90th percentile (15-day centred window).
* Heatwave: >= 3 consecutive hot days within the analysis season.
* Drought month: SPEI <= -1 at the scale set by config.SPEI_SCALE (default SPEI-1).
  PET from Hargreaves-Samani; the accumulated water balance is fitted with a log-logistic (generalised logistic) distribution per
  calendar month by unbiased L-moments (Vicente-Serrano et al. 2010; Begueria et al. 2014).
* CDHW day: a heatwave day that falls in a drought month.
* CDHW event: >= 3 consecutive CDHW days.
* Heat magnitude (Russo et al. 2015, HWMId-style): Md = (Tmax - T25)/(T75 - T25),
  where T25/T75 are the 25th/75th percentiles of baseline annual-maximum Tmax.
* CDHW severity on a day = Md x |SPEI|; annual severity = sum over CDHW days.
"""
import numpy as np
from scipy.stats import norm

from . import config as C


# ---------------------------------------------------------------------------
# run-length utilities (vectorised over cells)
# ---------------------------------------------------------------------------
def runs(flag, min_len):
    """flag: bool (T, C). Returns (in_run mask (T, C), starts list (t, c, length))."""
    T, Cn = flag.shape
    f = np.zeros((T + 2, Cn), dtype=np.int8)
    f[1:-1] = flag
    d = np.diff(f, axis=0)                    # (T+1, C): +1 at start, -1 just after end
    # nonzero on the transpose gives (cell, time) pairs sorted by cell then time,
    # so the k-th start and k-th end belong to the same run
    cells, starts = np.nonzero(d.T == 1)
    _, ends = np.nonzero(d.T == -1)
    length = ends - starts
    keep = length >= min_len
    cells, starts, length = cells[keep], starts[keep], length[keep]
    delta = np.zeros((T + 1, Cn), dtype=np.int32)
    np.add.at(delta, (starts, cells), 1)
    np.add.at(delta, (starts + length, cells), -1)
    in_run = np.cumsum(delta, axis=0)[:T] > 0
    return in_run, starts, cells, length


# ---------------------------------------------------------------------------
# heat
# ---------------------------------------------------------------------------
def doy_percentile(tmax_base, doy_base, q=C.HW_PERCENTILE, window=C.HW_WINDOW):
    """Calendar-day percentile threshold (365, C) from baseline daily Tmax (T, C)."""
    half = window // 2
    th = np.empty((365, tmax_base.shape[1]), "float32")
    for d in range(1, 366):
        win = ((np.arange(d - half, d + half + 1) - 1) % 365) + 1
        sel = np.isin(doy_base, win)
        th[d - 1] = np.percentile(tmax_base[sel], q, axis=0)
    return th


def heat_magnitude_bounds(tmax_base, year_base):
    years = np.unique(year_base)
    amax = np.stack([np.nanmax(tmax_base[year_base == y], axis=0) for y in years])
    return np.nanpercentile(amax, 25, axis=0), np.nanpercentile(amax, 75, axis=0)


# ---------------------------------------------------------------------------
# drought: Hargreaves PET and SPEI
# ---------------------------------------------------------------------------
def extraterrestrial_radiation(lat_deg, doy):
    """FAO-56 Ra in MJ m-2 day-1, shape (len(doy), len(lat))."""
    phi = np.deg2rad(lat_deg)[None, :]
    J = doy[:, None].astype(float)
    dr = 1 + 0.033 * np.cos(2 * np.pi * J / 365)
    dec = 0.409 * np.sin(2 * np.pi * J / 365 - 1.39)
    ws = np.arccos(np.clip(-np.tan(phi) * np.tan(dec), -1, 1))
    return (24 * 60 / np.pi) * 0.0820 * dr * (
        ws * np.sin(phi) * np.sin(dec) + np.cos(phi) * np.cos(dec) * np.sin(ws))


def pet_hargreaves(tmax, tmin, lat_cells, doy):
    ra = extraterrestrial_radiation(lat_cells, doy).astype("float32")
    tmean = (tmax + tmin) / 2
    dtr = np.clip(tmax - tmin, 0, None)
    return np.clip(np.float32(0.0023 * 0.408) * ra * (tmean + np.float32(17.8)) * np.sqrt(dtr), 0, None)


def _glo_fit(x):
    """Generalised-logistic (log-logistic) fit by unbiased L-moments, as in the SPEI R
    package (Begueria et al. 2014). x: (n, C). Returns xi, alpha, k."""
    xs = np.sort(x, axis=0)
    n = xs.shape[0]
    i = np.arange(1, n + 1)[:, None]
    b0 = xs.mean(axis=0)
    b1 = np.sum((i - 1) / (n - 1) * xs, axis=0) / n
    b2 = np.sum((i - 1) * (i - 2) / ((n - 1) * (n - 2)) * xs, axis=0) / n
    l1, l2, l3 = b0, 2 * b1 - b0, 6 * b2 - 6 * b1 + b0
    with np.errstate(all="ignore"):
        k = -l3 / l2
        small = np.abs(k) < 1e-6
        ks = np.where(small, 1.0, k)
        alpha = np.where(small, l2, l2 * np.sin(ks * np.pi) / (ks * np.pi))
        xi = np.where(small, l1, l1 - alpha * (1 / ks - np.pi / np.sin(ks * np.pi)))
    return xi, alpha, k


def _glo_cdf(x, xi, alpha, k):
    with np.errstate(all="ignore"):
        z = (x - xi) / alpha
        small = np.abs(k) < 1e-6
        arg = 1 - k * z
        y = np.where(small, z, -np.log(np.where(arg > 0, arg, np.nan)) / np.where(small, 1, k))
        F = 1 / (1 + np.exp(-y))
        # outside the distribution's bound: below lower bound (k<0) -> 0, above upper (k>0) -> 1
        F = np.where(np.isnan(y) & (k < 0), 0.0, F)
        F = np.where(np.isnan(y) & (k > 0), 1.0, F)
    return F


def spei(d_monthly, month_idx, base_sel, scale=C.SPEI_SCALE):
    """SPEI from monthly water balance d_monthly (M, C).

    month_idx: calendar month (1-12) of each row; base_sel: bool rows used for fitting.
    """
    M, Cn = d_monthly.shape
    acc = np.full_like(d_monthly, np.nan)
    cs = np.cumsum(np.vstack([np.zeros((1, Cn)), d_monthly]), axis=0)
    acc[scale - 1:] = cs[scale:] - cs[:-scale]
    out = np.full_like(acc, np.nan)
    for m in range(1, 13):
        rows = month_idx == m
        fit_rows = rows & base_sel & ~np.isnan(acc).any(axis=1)
        xi, alpha, k = _glo_fit(acc[fit_rows])
        F = _glo_cdf(acc[rows], xi, alpha, k)
        # fall back to a normal fit where the L-moment fit is degenerate
        bad = ~np.isfinite(xi) | ~np.isfinite(alpha) | (alpha <= 0)
        if bad.any():
            mu = np.nanmean(acc[fit_rows], axis=0)
            sd = np.nanstd(acc[fit_rows], axis=0) + 1e-9
            F = np.where(bad[None, :], norm.cdf((acc[rows] - mu) / sd), F)
        out[rows] = norm.ppf(np.clip(F, 1e-4, 1 - 1e-4))
    return out


# ---------------------------------------------------------------------------
# main entry
# ---------------------------------------------------------------------------
def compute_cdhw(tasmax, tasmin, pr, year, month, doy, lat_cells, baseline=C.BASELINE,
                 season=C.SEASON_MONTHS):
    """All inputs (T, C) or (T,). Returns dict metric -> (n_years, C), years array,
    plus a dict of diagnostics (thresholds, monthly SPEI)."""
    base = (year >= baseline[0]) & (year <= baseline[1])
    in_season = np.isin(month, season)

    # --- heat
    t90 = doy_percentile(tasmax[base], doy[base])
    hot = (tasmax > t90[doy - 1]) & in_season[:, None]
    hw, hw_st, hw_c, hw_len = runs(hot, C.HW_MIN_DAYS)
    t25, t75 = heat_magnitude_bounds(tasmax[base], year[base])
    md = np.clip((tasmax - t25) / np.maximum(t75 - t25, 0.1), 0, None).astype("float32")

    # --- drought (monthly)
    pet = pet_hargreaves(tasmax, tasmin, lat_cells, doy)
    ym = year * 12 + (month - 1)
    uniq, inv = np.unique(ym, return_inverse=True)
    # monthly sums of P - PET (data are in time order, so reduceat on month starts)
    starts = np.r_[0, np.nonzero(np.diff(inv))[0] + 1]
    dm = np.add.reduceat(pr - pet, starts, axis=0, dtype=np.float64)
    del pet
    m_month = (uniq % 12) + 1
    m_year = uniq // 12
    m_base = (m_year >= baseline[0]) & (m_year <= baseline[1])
    spei_m = spei(dm, m_month, m_base)
    drought_m = spei_m <= C.DROUGHT_THRESHOLD
    spei_d = spei_m[inv]
    drought_d = drought_m[inv]

    # --- compound
    cd = hw & drought_d
    cdhw, cd_st, cd_c, cd_len = runs(cd, C.CDHW_MIN_DAYS)
    sev_d = np.where(cdhw, md * np.abs(np.nan_to_num(spei_d)).astype("float32"), np.float32(0))
    del md, spei_d, drought_d, cd

    years = np.unique(year)
    yi = np.searchsorted(years, year)
    ny, Cn = len(years), tasmax.shape[1]

    ystart = np.r_[0, np.nonzero(np.diff(yi))[0] + 1]

    def ysum(x):
        return np.add.reduceat(x, ystart, axis=0, dtype=np.float64)

    def ycount(st, c):
        out = np.zeros((ny, Cn))
        np.add.at(out, (yi[st], c), 1)
        return out

    maxdur = np.zeros((ny, Cn))
    np.maximum.at(maxdur, (yi[cd_st], cd_c), cd_len)
    m_in_season = np.isin(m_month, season)
    myi = np.searchsorted(years, m_year)
    dmon = np.zeros((ny, Cn))
    np.add.at(dmon, myi, (drought_m & m_in_season[:, None]).astype(float))

    metrics = {
        "cdhw_freq": ycount(cd_st, cd_c),
        "cdhw_days": ysum(cdhw),
        "cdhw_maxdur": maxdur,
        "cdhw_sev": ysum(sev_d),
        "hw_freq": ycount(hw_st, hw_c),
        "hw_days": ysum(hw),
        "drought_months": dmon,
    }
    diag = {"t90": t90, "spei": spei_m, "spei_year": m_year, "spei_month": m_month}
    return metrics, years, diag
