"""Download daily ERA5-Land Tmax, Tmin and precipitation for Pakistan from Google Earth Engine.

ERA5-Land (0.1 deg) is averaged onto the pipeline's 0.25 deg grid on the
Earth Engine side (reduceResolution + mean), and pulled year by year with
ee.data.computePixels, which is much faster than Drive exports.
Output: ERA5_DIR/era5land_<var>_<year>.nc and a merged era5land_daily.nc
"""
import io
import os
import time
import numpy as np
import pandas as pd
import xarray as xr

from . import config as C
from .grid import target_grid, to_noleap, standardise_units


def init_ee(project=None):
    import ee
    try:
        ee.Initialize(project=project or C.GEE_PROJECT)
    except Exception:
        ee.Authenticate()
        ee.Initialize(project=project or C.GEE_PROJECT)
    return ee


def _grid():
    lat, lon = target_grid()
    return {
        "dimensions": {"width": len(lon), "height": len(lat)},
        "affineTransform": {
            "scaleX": C.RES, "shearX": 0, "translateX": float(lon[0] - C.RES / 2),
            "shearY": 0, "scaleY": -C.RES, "translateY": float(lat[-1] + C.RES / 2),
        },
        "crsCode": "EPSG:4326",
    }


def fetch_year(ee, band, year, retries=4):
    coll = (ee.ImageCollection(C.ERA5_COLLECTION)
            .filterDate(f"{year}-01-01", f"{year + 1}-01-01")
            .select(band))
    dates = coll.aggregate_array("system:index").getInfo()   # e.g. '19850101'
    native = coll.first().projection()

    def prep(img):
        return (img.setDefaultProjection(native)
                .reduceResolution(reducer=ee.Reducer.mean(), maxPixels=256)
                .unmask(-9999).toFloat())

    # short band names keep the .npy header small (numpy refuses headers > 10 kB by default)
    short = [f"d{i}" for i in range(len(dates))]
    stack = coll.map(prep).toBands().rename(short)
    # ask for raw .npy bytes and parse them ourselves with a larger header limit
    req = {"expression": stack, "fileFormat": "NPY", "grid": _grid()}
    for attempt in range(retries):
        try:
            raw = ee.data.computePixels(req)
            if isinstance(raw, (bytes, bytearray)):
                arr = np.load(io.BytesIO(raw), allow_pickle=False, max_header_size=10**6)
            else:
                arr = raw
            break
        except Exception as e:
            if attempt == retries - 1:
                raise
            print(f"  retry {band} {year}: {e}")
            time.sleep(15 * (attempt + 1))
    data = np.stack([arr[n] for n in short]).astype("float32")      # (time, y, x), north first
    data[data <= -9998] = np.nan
    data = data[:, ::-1, :]                                          # south first
    times = pd.to_datetime([d[:8] for d in dates], format="%Y%m%d")
    lat, lon = target_grid()
    return xr.DataArray(data, dims=("time", "lat", "lon"),
                        coords={"time": times, "lat": lat, "lon": lon})


def download_era5(project=None, years=None, overwrite=False):
    ee = init_ee(project)
    y0, y1 = years or C.ERA5_YEARS
    os.makedirs(C.ERA5_DIR, exist_ok=True)
    for band, var in C.ERA5_BANDS.items():
        for y in range(y0, y1 + 1):
            path = os.path.join(C.ERA5_DIR, f"era5land_{var}_{y}.nc")
            if os.path.exists(path) and not overwrite:
                continue
            t = time.time()
            da = fetch_year(ee, band, y)
            da.attrs["units"] = "K" if var != "pr" else "m"
            da.name = var
            da.to_netcdf(path)
            print(f"ERA5-Land {var} {y}: {time.time() - t:.1f}s")
    return merge_era5(years=(y0, y1))


def merge_era5(years=None):
    y0, y1 = years or C.ERA5_YEARS
    out = {}
    for var in C.ERA5_BANDS.values():
        files = [os.path.join(C.ERA5_DIR, f"era5land_{var}_{y}.nc") for y in range(y0, y1 + 1)]
        da = xr.open_mfdataset(files, combine="by_coords")[var].load()
        da = standardise_units(da, var)
        out[var] = to_noleap(da).astype("float32")
    ds = xr.Dataset(out)
    ds.attrs["source"] = f"{C.ERA5_COLLECTION} via Google Earth Engine, mean-aggregated to {C.RES} deg"
    path = os.path.join(C.ERA5_DIR, "era5land_daily.nc")
    ds.to_netcdf(path, encoding={v: {"zlib": True, "complevel": 4} for v in ds.data_vars})
    return path


def load_era5():
    return xr.open_dataset(os.path.join(C.ERA5_DIR, "era5land_daily.nc")).load()
