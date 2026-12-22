"""Run the CDHW analysis for ERA5 and for every model x scenario, raw and bias-corrected.

Outputs (annual metrics on the 0.25 deg grid, NaN outside Pakistan):
    INDEX_DIR/era5_cdhw.nc
    INDEX_DIR/<model>_<ssp>_<raw|bc>.nc     (baseline years to 2100)
Each model is processed in memory and only these small files are kept, so the
pipeline can resume after a Colab disconnect (finished files are skipped).
"""
import os
import time
import numpy as np
import xarray as xr

from . import config as C
from .grid import target_grid, pakistan_mask, regrid_to_target
from .data_cmip6 import load_native
from .data_era5 import load_era5
from .bc import bias_correct, VARS
from .indices import compute_cdhw


# ---------------------------------------------------------------------------
# flatten / unflatten between (time, lat, lon) and (time, cell)
# ---------------------------------------------------------------------------
class Cells:
    def __init__(self, mask):
        self.mask = mask.values.astype(bool)
        self.lat, self.lon = target_grid()
        self.iy, self.ix = np.nonzero(self.mask)
        self.lat_cells = self.lat[self.iy]

    def flat(self, da):
        return da.values[:, self.iy, self.ix].astype("float32")

    def grid(self, arr, years, name=None):
        out = np.full((arr.shape[0],) + self.mask.shape, np.nan, "float32")
        out[:, self.iy, self.ix] = arr
        return xr.DataArray(out, dims=("year", "lat", "lon"),
                            coords={"year": years, "lat": self.lat, "lon": self.lon}, name=name)


def time_info(da):
    return {"year": da.time.dt.year.values, "month": da.time.dt.month.values,
            "doy": da.time.dt.dayofyear.values}


def _metrics_to_ds(cells, metrics, years, attrs):
    ds = xr.Dataset({k: cells.grid(v, years, k) for k, v in metrics.items()})
    for k, desc in C.METRICS.items():
        ds[k].attrs["long_name"] = desc
    ds.attrs.update(attrs)
    ds.attrs["season_months"] = str(C.SEASON_MONTHS)
    ds.attrs["baseline"] = f"{C.BASELINE[0]}-{C.BASELINE[1]}"
    ds.attrs["settings"] = settings_tag()
    return ds


def settings_tag():
    """Settings that change the metrics; files made with other settings are recomputed."""
    return (f"spei{C.SPEI_SCALE}_thr{C.DROUGHT_THRESHOLD}_hw{C.HW_PERCENTILE}p{C.HW_MIN_DAYS}d"
            f"_cd{C.CDHW_MIN_DAYS}d_season{''.join(map(str, C.SEASON_MONTHS))}_base{C.BASELINE[0]}-{C.BASELINE[1]}")


def is_current(path):
    """True if the index file exists and was made with the current settings."""
    if not os.path.exists(path):
        return False
    with xr.open_dataset(path) as ds:
        return ds.attrs.get("settings") == settings_tag()


def _save(ds, path):
    enc = {v: {"zlib": True, "complevel": 4} for v in ds.data_vars}
    ds.to_netcdf(path, encoding=enc)


# ---------------------------------------------------------------------------
# ERA5
# ---------------------------------------------------------------------------
def load_reference(cells):
    era = load_era5().sel(time=slice(f"{C.BASELINE[0]}-01-01", f"{C.BASELINE[1]}-12-31"))
    ref = {v: cells.flat(era[v]) for v in VARS}
    # cells missing in ERA5-Land (rare coastal cells): fill from nearest valid cell
    for v in VARS:
        bad = np.isnan(ref[v]).all(axis=0)
        if bad.any():
            good = np.nonzero(~bad)[0]
            for c in np.nonzero(bad)[0]:
                d = (cells.iy[good] - cells.iy[c]) ** 2 + (cells.ix[good] - cells.ix[c]) ** 2
                ref[v][:, c] = ref[v][:, good[np.argmin(d)]]
        ref[v] = np.where(np.isnan(ref[v]), np.nanmean(ref[v], axis=0), ref[v])
    return ref, time_info(era.tasmax)


def run_era5(overwrite=False):
    path = os.path.join(C.INDEX_DIR, "era5_cdhw.nc")
    if is_current(path) and not overwrite:
        return path
    cells = Cells(pakistan_mask())
    ref, ti = load_reference(cells)
    metrics, years, diag = compute_cdhw(ref["tasmax"], ref["tasmin"], ref["pr"],
                                        ti["year"], ti["month"], ti["doy"], cells.lat_cells)
    _save(_metrics_to_ds(cells, metrics, years, {"dataset": "ERA5-Land", "version": "obs"}), path)
    return path


# ---------------------------------------------------------------------------
# models
# ---------------------------------------------------------------------------
def _regridded(model, experiment, cells):
    ds = load_native(model, experiment)
    if experiment == "historical":      # only the baseline years are used
        ds = ds.sel(time=slice(str(C.BASELINE[0]), str(C.BASELINE[1])))
    out = {}
    for v in VARS:
        da = regrid_to_target(ds[v].ffill("time").bfill("time"))
        out[v] = cells.flat(da)
        if v == "pr":
            out[v] = np.clip(out[v], 0, None)
    return out, time_info(ds.tasmax)


def _concat(a, b):
    return {k: np.concatenate([a[k], b[k]]) for k in a}


def run_model(model, scenarios=None, bc_method="mbcn", overwrite=False, ref=None, bc_workers=None):
    """Raw and bias-corrected CDHW metrics for one model and all its scenarios."""
    cells = Cells(pakistan_mask())
    scenarios = scenarios or C.SCENARIOS
    todo = [s for s in scenarios
            if overwrite or not all(is_current(os.path.join(C.INDEX_DIR, f"{model}_{s}_{k}.nc"))
                                    for k in ("raw", "bc"))]
    if not todo:
        print(f"{model}: already done")
        return
    t0 = time.time()
    ref_v, ref_t = ref if ref is not None else load_reference(cells)
    hist, hist_t = _regridded(model, "historical", cells)
    futs = {s: _regridded(model, s, cells) for s in todo}
    print(f"  {model}: data loaded and regridded ({time.time() - t0:.0f}s)", flush=True)

    def indices_and_save(h, f, tt, ssp, kind, label):
        d = _concat(h, f)
        m, yrs, _ = compute_cdhw(d["tasmax"], d["tasmin"], d["pr"],
                                 tt["year"], tt["month"], tt["doy"], cells.lat_cells)
        _save(_metrics_to_ds(cells, m, yrs, {"dataset": model, "member": C.MODELS[model],
                                            "scenario": ssp, "version": label}),
              os.path.join(C.INDEX_DIR, f"{model}_{ssp}_{kind}.nc"))

    # raw (regridded, not bias-corrected)
    for s in todo:
        fut, fut_t = futs[s]
        indices_and_save(hist, fut, _concat(hist_t, fut_t), s, "raw", "raw (bilinear to 0.25 deg)")
    print(f"  {model}: raw indices done ({time.time() - t0:.0f}s)", flush=True)

    # bias-corrected: historical + all scenarios corrected together
    hbc, fbc = bias_correct(ref_v, ref_t, hist, hist_t, futs, method=bc_method, workers=bc_workers)
    for s in todo:
        indices_and_save(hbc, fbc[s], _concat(hist_t, futs[s][1]), s, "bc",
                         f"bias-corrected ({bc_method} vs ERA5-Land {C.BASELINE[0]}-{C.BASELINE[1]})")
    print(f"{model}: done in {time.time() - t0:.0f}s", flush=True)


def run_all(models=None, scenarios=None, bc_method="mbcn", overwrite=False, bc_workers=None):
    """bc_workers: months bias-corrected in parallel (default 2). Use 1 if Colab runs out of RAM."""
    C.ensure_dirs()
    run_era5(overwrite=overwrite)
    cells = Cells(pakistan_mask())
    ref = load_reference(cells)
    failed = []
    for model in (models or list(C.MODELS)):
        try:
            run_model(model, scenarios, bc_method, overwrite, ref=ref, bc_workers=bc_workers)
        except Exception as e:
            failed.append((model, str(e)))
            print(f"FAILED {model}: {e}")
    return failed
