"""Maps and charts of projected CDHW changes."""
import os
import numpy as np
import pandas as pd
import xarray as xr
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm

from . import config as C
from .analysis import (era5, load_metric, area_mean, changes, ensemble_stats,
                       province_table, baseline_and_future_table)

SSP_COLORS = {"ssp126": "#1d3354", "ssp245": "#e9dc3d", "ssp370": "#f11111", "ssp585": "#830b22"}
SSP_LABELS = {"ssp126": "SSP1-2.6", "ssp245": "SSP2-4.5", "ssp370": "SSP3-7.0", "ssp585": "SSP5-8.5"}
VERSION_LABELS = {"raw": "raw CMIP6", "bc": "bias-corrected CMIP6"}

_PROV = None
_BND = None


def _boundary():
    global _BND
    if _BND is None:
        try:
            from .grid import boundary
            import geopandas as gpd
            _BND = gpd.GeoSeries([boundary(buffered=False)], crs=4326)
        except Exception as e:
            print("boundary outline unavailable:", e)
            _BND = False
    return _BND


def _provinces():
    global _PROV
    if _PROV is None:
        try:
            from .grid import provinces
            _PROV = provinces()
        except Exception as e:      # plotting still works without outlines
            print("province outlines unavailable:", e)
            _PROV = False
    return _PROV


def draw_map(ax, da, title="", robust=None, **kw):
    im = ax.pcolormesh(da.lon, da.lat, da.values, shading="nearest", **kw)
    prov = _provinces()
    if prov is not False:
        prov.boundary.plot(ax=ax, color="k", lw=0.3)
    bnd = _boundary()
    if bnd is not False:
        bnd.boundary.plot(ax=ax, color="k", lw=0.8)
    if robust is not None:
        yy, xx = np.meshgrid(da.lat.values, da.lon.values, indexing="ij")
        sel = robust.values & np.isfinite(da.values)
        ax.scatter(xx[sel][::2], yy[sel][::2], s=0.6, c="k", marker=".", lw=0)
    ax.set_xlim(C.LON_MIN - 0.5, C.LON_MAX + 0.5)
    ax.set_ylim(C.LAT_MIN - 0.5, C.LAT_MAX + 0.5)
    ax.set_aspect(1 / np.cos(np.deg2rad(30)))
    ax.set_title(title, fontsize=10)
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.tick_params(labelsize=7)
    return im


def change_maps(metric, version="bc", da=None):
    """4 SSPs x 3 periods grid of ensemble-median change; dots = >=80% of models agree on sign."""
    da = load_metric(metric, version) if da is None else da
    med, robust = ensemble_stats(changes(da))
    vals = med.values[np.isfinite(med.values)]
    lim = float(np.nanpercentile(np.abs(vals), 98)) or 1.0
    pos_only = np.nanpercentile(vals, 2) >= 0
    fig, axes = plt.subplots(len(C.SCENARIOS), len(C.PERIODS), figsize=(13, 13.5),
                             gridspec_kw={"hspace": 0.25, "wspace": 0.12})
    for i, s in enumerate(C.SCENARIOS):
        for j, p in enumerate(C.PERIODS):
            kw = dict(cmap="YlOrRd", vmin=0, vmax=lim) if pos_only else \
                dict(cmap="RdBu_r", norm=TwoSlopeNorm(0, -lim, lim))
            im = draw_map(axes[i, j], med.sel(scenario=s, period=p), robust=robust.sel(scenario=s, period=p),
                          title=f"{SSP_LABELS[s]}, {p}", **kw)
    n = da.sizes["model"]
    fig.colorbar(im, ax=axes, shrink=0.6, label=f"Change in {C.METRICS[metric].lower()}\nvs {C.BL}")
    fig.suptitle(f"{C.METRICS[metric]}: ensemble median change ({VERSION_LABELS[version]}, {n} models)\n"
                 f"dots: at least 80% of models agree on the sign", fontsize=12)
    path = os.path.join(C.FIG_DIR, f"map_change_{metric}_{version}.png")
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def future_maps(metric, version="bc", da=None):
    """Absolute values: baseline (ERA5 + model median) and each period for each SSP."""
    da = load_metric(metric, version) if da is None else da
    base = da.sel(year=slice(*C.BASELINE)).mean("year").median(("model", "scenario"))
    obs = era5()[metric].mean("year")
    fields = {(s, p): da.sel(scenario=s, year=slice(*yr)).mean("year").median("model")
              for s in C.SCENARIOS for p, yr in C.PERIODS.items()}
    vmax = float(np.nanpercentile(np.concatenate([f.values.ravel() for f in fields.values()]), 98))
    fig, axes = plt.subplots(len(C.SCENARIOS), len(C.PERIODS) + 1, figsize=(17, 13.5),
                             gridspec_kw={"hspace": 0.25, "wspace": 0.12})
    for i, s in enumerate(C.SCENARIOS):
        f0 = obs if i == 0 else base
        t0 = f"ERA5-Land {C.BL}" if i == 0 else f"Models {C.BL}"
        if i >= 2:
            axes[i, 0].axis("off")
        else:
            draw_map(axes[i, 0], f0, title=t0, cmap="YlOrRd", vmin=0, vmax=vmax)
        for j, p in enumerate(C.PERIODS):
            im = draw_map(axes[i, j + 1], fields[(s, p)], title=f"{SSP_LABELS[s]}, {p}",
                          cmap="YlOrRd", vmin=0, vmax=vmax)
    fig.colorbar(im, ax=axes, shrink=0.6, label=C.METRICS[metric])
    fig.suptitle(f"{C.METRICS[metric]} ({VERSION_LABELS[version]}, ensemble median)", fontsize=12)
    path = os.path.join(C.FIG_DIR, f"map_absolute_{metric}_{version}.png")
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def timeseries(metric, version="bc", da=None, smooth=10):
    """Pakistan-mean annual series (baseline to 2100), ensemble median and 10-90% range per SSP."""
    da = load_metric(metric, version) if da is None else da
    ts = area_mean(da)
    if smooth:
        ts = ts.rolling(year=smooth, center=True, min_periods=smooth // 2).mean()
    fig, ax = plt.subplots(figsize=(10, 5))
    for s in C.SCENARIOS:
        x = ts.sel(scenario=s)
        yrs = x.year.values
        fut = yrs >= C.FUTURE[0]
        ax.fill_between(yrs[fut], x.quantile(0.1, "model").values[fut], x.quantile(0.9, "model").values[fut],
                        color=SSP_COLORS[s], alpha=0.15, lw=0)
        ax.plot(yrs[fut], x.median("model").values[fut], color=SSP_COLORS[s], lw=2, label=SSP_LABELS[s])
    h = ts.sel(scenario=C.SCENARIOS[0], year=slice(None, C.FUTURE[0] - 1))
    ax.fill_between(h.year, h.quantile(0.1, "model"), h.quantile(0.9, "model"), color="grey", alpha=0.2, lw=0)
    ax.plot(h.year, h.median("model"), color="grey", lw=2, label="Historical (models)")
    e = area_mean(era5()[metric])
    if smooth:
        e = e.rolling(year=smooth, center=True, min_periods=smooth // 2).mean()
    ax.plot(e.year, e, "k", lw=2, label="ERA5-Land")
    for p, (a, b) in C.PERIODS.items():
        ax.axvspan(a, b, color="k", alpha=0.03)
    ax.set_xlabel("Year")
    ax.set_ylabel(C.METRICS[metric])
    ax.set_title(f"Pakistan mean, {VERSION_LABELS[version]} ({da.sizes['model']} models, "
                 f"{smooth}-yr running mean, shading = 10-90% of models)", fontsize=10)
    ax.legend(fontsize=8, ncol=3)
    ax.grid(alpha=0.3)
    path = os.path.join(C.FIG_DIR, f"timeseries_{metric}_{version}.png")
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def province_bars(metric, version="bc"):
    df = province_table(metric, version)
    regions = list(dict.fromkeys(df.region))
    fig, axes = plt.subplots(1, len(C.PERIODS), figsize=(16, 5), sharey=True)
    w = 0.8 / len(C.SCENARIOS)
    x = np.arange(len(regions))
    for ax, p in zip(axes, C.PERIODS):
        for k, s in enumerate(C.SCENARIOS):
            d = df[(df.period == p) & (df.scenario == s)].set_index("region").reindex(regions)
            ax.bar(x + (k - 1.5) * w, d["median"], w, color=SSP_COLORS[s], label=SSP_LABELS[s],
                   yerr=[d["median"] - d["p10"], d["p90"] - d["median"]], capsize=2,
                   error_kw={"lw": 0.6})
        ax.set_xticks(x, regions, rotation=45, ha="right", fontsize=8)
        ax.set_title(p)
        ax.axhline(0, color="k", lw=0.5)
        ax.grid(axis="y", alpha=0.3)
    axes[0].set_ylabel(f"Change in {C.METRICS[metric].lower()}")
    axes[0].legend(fontsize=8)
    fig.suptitle(f"{C.METRICS[metric]}: change by province ({VERSION_LABELS[version]}; "
                 "bars = ensemble median, whiskers = 10-90%)", fontsize=11)
    path = os.path.join(C.FIG_DIR, f"province_change_{metric}_{version}.png")
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def raw_vs_bc(metric):
    """Pakistan-mean change: distribution across models, raw vs bias-corrected."""
    rows = []
    for v in ("raw", "bc"):
        chg = area_mean(changes(load_metric(metric, v)))
        for p in chg.period.values:
            for s in chg.scenario.values:
                for m, val in zip(chg.model.values, chg.sel(period=p, scenario=s).values):
                    rows.append({"version": v, "period": p, "scenario": s, "model": m, "change": val})
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(C.TABLE_DIR, f"raw_vs_bc_change_{metric}.csv"), index=False)
    fig, axes = plt.subplots(1, len(C.PERIODS), figsize=(16, 4.8), sharey=True)
    for ax, p in zip(axes, C.PERIODS):
        pos, data, cols = [], [], []
        for k, s in enumerate(C.SCENARIOS):
            for j, v in enumerate(("raw", "bc")):
                d = df[(df.period == p) & (df.scenario == s) & (df.version == v)].change.dropna()
                pos.append(k * 3 + j)
                data.append(d.values)
                cols.append(SSP_COLORS[s])
        bp = ax.boxplot(data, positions=pos, widths=0.8, patch_artist=True, showfliers=False)
        for patch, c, ps in zip(bp["boxes"], cols, pos):
            patch.set_facecolor(c)
            patch.set_alpha(0.45 if ps % 3 == 0 else 0.95)
            patch.set_hatch("//" if ps % 3 == 0 else "")
        ax.set_xticks([k * 3 + 0.5 for k in range(len(C.SCENARIOS))], [SSP_LABELS[s] for s in C.SCENARIOS])
        ax.set_title(p)
        ax.axhline(0, color="k", lw=0.5)
        ax.grid(axis="y", alpha=0.3)
    axes[0].set_ylabel(f"Change in {C.METRICS[metric].lower()}")
    fig.suptitle(f"{C.METRICS[metric]}: Pakistan-mean change across models "
                 "(hatched = raw, solid = bias-corrected)", fontsize=11)
    path = os.path.join(C.FIG_DIR, f"raw_vs_bc_{metric}.png")
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def make_all(metrics=("cdhw_freq", "cdhw_days", "cdhw_maxdur", "cdhw_sev",
                      "hw_days", "drought_months")):
    os.makedirs(C.FIG_DIR, exist_ok=True)
    os.makedirs(C.TABLE_DIR, exist_ok=True)
    paths = []
    for v in ("raw", "bc"):
        baseline_and_future_table(v)
        for met in metrics:
            da = load_metric(met, v)
            paths += [change_maps(met, v, da), future_maps(met, v, da), timeseries(met, v, da),
                      province_bars(met, v)]
    for met in metrics:
        paths.append(raw_vs_bc(met))
    return paths
