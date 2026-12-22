"""Load the per-dataset CDHW metric files and build ensemble statistics."""
import os
import numpy as np
import pandas as pd
import xarray as xr

from . import config as C


def era5():
    return xr.open_dataset(os.path.join(C.INDEX_DIR, "era5_cdhw.nc")).load()


def available_models(version="bc"):
    return [m for m in C.MODELS
            if all(os.path.exists(os.path.join(C.INDEX_DIR, f"{m}_{s}_{version}.nc"))
                   for s in C.SCENARIOS)]


def load_metric(metric, version="bc", models=None):
    """DataArray (model, scenario, year, lat, lon)."""
    models = models or available_models(version)
    per_model = []
    for m in models:
        per_s = [xr.open_dataset(os.path.join(C.INDEX_DIR, f"{m}_{s}_{version}.nc"))[metric]
                 .load() for s in C.SCENARIOS]
        # align on common years (some models stop in 2099)
        per_model.append(xr.concat(per_s, dim=pd.Index(C.SCENARIOS, name="scenario"), join="outer"))
    return xr.concat(per_model, dim=pd.Index(models, name="model"), join="outer")


def area_mean(da):
    w = np.cos(np.deg2rad(da.lat))
    return da.weighted(w.fillna(0)).mean(("lat", "lon"))


def period_mean(da, period):
    return da.sel(year=slice(*period)).mean("year")


def changes(da):
    """Change vs each model's own baseline, for every period.
    Returns DataArray (period, model, scenario, lat, lon)."""
    base = period_mean(da, C.BASELINE)
    out = [period_mean(da, p) - base for p in C.PERIODS.values()]
    return xr.concat(out, dim=pd.Index(list(C.PERIODS), name="period"))


def ensemble_stats(chg, agree=0.8):
    """Median change and a boolean 'robust' flag where >= agree of models share its sign."""
    med = chg.median("model")
    sign = np.sign(chg)
    frac = (sign == np.sign(med)).sum("model") / chg.sizes["model"]
    return med, frac >= agree


def province_table(metric, version="bc"):
    """Province-level (and all-Pakistan) change: ensemble median, p10, p90 for each SSP and period."""
    from .grid import province_masks
    da = load_metric(metric, version)
    chg = changes(da)
    pmask, names = province_masks()
    rows = []
    regions = {"Pakistan": chg.notnull().isel(period=0, model=0, scenario=0)}
    for i, n in names.items():
        regions[n] = (pmask == i)
    for rname, rm in regions.items():
        if int(rm.sum()) == 0:
            continue
        reg = area_mean(chg.where(rm))
        for p in reg.period.values:
            for s in reg.scenario.values:
                v = reg.sel(period=p, scenario=s).values
                v = v[np.isfinite(v)]
                rows.append({"region": rname, "period": p, "scenario": s, "metric": metric,
                             "version": version, "median": np.median(v),
                             "p10": np.percentile(v, 10), "p90": np.percentile(v, 90),
                             "n_models": len(v)})
    df = pd.DataFrame(rows)
    os.makedirs(C.TABLE_DIR, exist_ok=True)
    df.to_csv(os.path.join(C.TABLE_DIR, f"province_change_{metric}_{version}.csv"), index=False)
    return df


def baseline_and_future_table(version="bc"):
    """Pakistan-mean absolute values (baseline and each period) for all metrics."""
    rows = []
    e = era5()
    for metric in C.METRICS:
        da = area_mean(load_metric(metric, version))
        for s in C.SCENARIOS:
            for pname, p in {f"baseline ({C.BL})": C.BASELINE, **C.PERIODS}.items():
                v = da.sel(scenario=s, year=slice(*p)).mean("year").values
                v = v[np.isfinite(v)]
                rows.append({"metric": metric, "scenario": s, "period": pname, "version": version,
                             "median": np.median(v), "p10": np.percentile(v, 10),
                             "p90": np.percentile(v, 90)})
        rows.append({"metric": metric, "scenario": "ERA5-Land", "period": f"baseline ({C.BL})",
                     "version": "obs", "median": float(area_mean(e[metric]).mean())})
    df = pd.DataFrame(rows)
    os.makedirs(C.TABLE_DIR, exist_ok=True)
    df.to_csv(os.path.join(C.TABLE_DIR, f"pakistan_mean_values_{version}.csv"), index=False)
    return df
