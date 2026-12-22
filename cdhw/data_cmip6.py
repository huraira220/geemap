"""Download Pakistan subsets of raw CMIP6 daily data from the Pangeo Google Cloud archive.

Data are saved at the native GCM resolution (small files, a few MB each),
on a noleap calendar, in degC and mm/day:
    RAW_CMIP6_DIR/<model>/<model>_<experiment>_<var>.nc
"""
import os
import threading
import time
import numpy as np
import pandas as pd
import xarray as xr

from . import config as C
from .grid import to_noleap, standardise_units

_CATALOG = None
# Opening a zarr store decodes its time axis; doing that in several threads at
# once can leave time undecoded, so opening is serialised (downloads stay parallel).
_OPEN_LOCK = threading.Lock()


def catalog():
    global _CATALOG
    if _CATALOG is None:
        df = pd.read_csv(C.PANGEO_CATALOG)
        df = df[(df.table_id == "day") & df.variable_id.isin(C.VARIABLES)
                & df.experiment_id.isin(["historical"] + C.SCENARIOS)
                & df.source_id.isin(list(C.MODELS))]
        _CATALOG = df
    return _CATALOG


def find_stores(model, experiment, var):
    """All Pangeo stores for this model/experiment/variable, newest version first.
    Some models have several (e.g. ACCESS-CM2 ssp585 has a separate 2251-2300 store)."""
    df = catalog()
    member = C.MODELS[model]
    hit = df[(df.source_id == model) & (df.experiment_id == experiment)
             & (df.variable_id == var) & (df.member_id == member)]
    if hit.empty:
        raise FileNotFoundError(f"No Pangeo store for {model} {experiment} {member} {var}")
    hit = hit.assign(_gn=(hit.grid_label == "gn")).sort_values(["_gn", "version"], ascending=False)
    return list(hit.zstore)


def _years(experiment):
    return C.BASELINE if experiment == "historical" else C.FUTURE


def _open_covering(stores, y0, y1):
    """Open the newest store covering y0-y1; if none covers it alone, merge the stores
    that overlap the period."""
    parts = []
    for z in stores:
        with _OPEN_LOCK:
            ds = _open(z)
            ds["time"].load()
        if ds.sizes["time"] == 0:
            continue
        a, b = int(ds.time.dt.year.min()), int(ds.time.dt.year.max())
        if a <= y0 and b >= y1:
            ds.attrs["_store"] = z
            return ds
        if b >= y0 and a <= y1:
            parts.append(ds)
    if not parts:
        raise FileNotFoundError(f"no store covers {y0}-{y1}: {stores}")
    ds = xr.concat(parts, "time", data_vars="minimal", coords="minimal", compat="override")
    ds = ds.sortby("time")
    _, keep = np.unique(ds.time.values, return_index=True)
    ds = ds.isel(time=np.sort(keep))
    ds.attrs["_store"] = " + ".join(stores)
    return ds


def _load_lowmem(da, years_per_piece=10):
    """Load the Pakistan subset a decade at a time, at most two zarr chunks at once.
    Pangeo chunks are global and up to ~160 MB, so dask's default parallel reads
    across several download threads can exhaust Colab's RAM."""
    import dask
    yrs = da.time.dt.year.values
    pieces = []
    with dask.config.set(scheduler="threads", num_workers=2):
        for y in range(int(yrs.min()), int(yrs.max()) + 1, years_per_piece):
            sel = (yrs >= y) & (yrs < y + years_per_piece)
            pieces.append(da.isel(time=np.nonzero(sel)[0]).load())
    return xr.concat(pieces, "time")


def _open(zstore):
    kw = dict(storage_options={"token": "anon"}, consolidated=True)
    try:   # xarray >= 2025.01
        return xr.open_zarr(zstore, decode_times=xr.coders.CFDatetimeCoder(use_cftime=True), **kw)
    except AttributeError:
        return xr.open_zarr(zstore, use_cftime=True, **kw)


def out_path(model, experiment, var):
    return os.path.join(C.RAW_CMIP6_DIR, model, f"{model}_{experiment}_{var}.nc")


def download_one(model, experiment, var, overwrite=False, retries=3):
    path = out_path(model, experiment, var)
    if os.path.exists(path) and not overwrite:
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    stores = find_stores(model, experiment, var)
    y0, y1 = _years(experiment)
    for attempt in range(retries):
        try:
            ds = _open_covering(stores, y0, y1)
            da = ds[var]
            if "latitude" in da.dims:
                da = da.rename(latitude="lat", longitude="lon")
            # longitudes to -180..180 so the Pakistan box is contiguous
            da = da.assign_coords(lon=((da.lon + 180) % 360) - 180).sortby("lon").sortby("lat")
            da = da.sel(lat=slice(C.LAT_MIN - C.BUFFER, C.LAT_MAX + C.BUFFER),
                        lon=slice(C.LON_MIN - C.BUFFER, C.LON_MAX + C.BUFFER),
                        time=slice(str(y0), str(y1)))   # year strings work for 360-day calendars
            da = da.drop_vars([c for c in da.coords if c not in ("time", "lat", "lon")])
            da = _load_lowmem(da)
            da = to_noleap(da)
            break
        except Exception as e:  # network hiccups on long runs
            if attempt == retries - 1:
                raise
            print(f"  retry {model} {experiment} {var}: {e}")
            time.sleep(10)
    da = standardise_units(da, var).astype("float32")
    n_years = len(set(da.time.dt.year.values))
    if n_years < (y1 - y0 + 1) - 1:   # allow a missing final year (some models end 2099)
        print(f"  WARNING {model} {experiment} {var}: only {n_years} years")
    da.name = var
    da.attrs.update(model=model, experiment=experiment, member=C.MODELS[model], source=ds.attrs.get("_store", ""))
    da.to_netcdf(path, encoding={var: {"zlib": True, "complevel": 4}})
    return path


def download_all(models=None, experiments=None, overwrite=False, workers=3):
    """Download every model/experiment/variable, `workers` files at a time.
    Safe to re-run: finished files are skipped."""
    from concurrent.futures import ThreadPoolExecutor, as_completed
    models = models or list(C.MODELS)
    experiments = experiments or ["historical"] + C.SCENARIOS
    catalog()   # load once before threads start
    failed = []
    for m in models:
        t = time.time()
        jobs = [(m, e, v) for e in experiments for v in C.VARIABLES]
        with ThreadPoolExecutor(workers) as ex:
            futs = {ex.submit(download_one, *j, overwrite=overwrite): j for j in jobs}
            for f in as_completed(futs):
                try:
                    f.result()
                except Exception as err:
                    failed.append((*futs[f], str(err)))
                    print(f"  FAILED {futs[f]}: {err}")
        print(f"{m}: done in {time.time() - t:.0f}s")
    return failed


def load_native(model, experiment):
    """Dataset with tasmax, tasmin, pr at native grid."""
    return xr.merge([xr.open_dataarray(out_path(model, experiment, v)) for v in C.VARIABLES],
                    join="inner", compat="override").load()
