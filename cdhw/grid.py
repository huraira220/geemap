"""Target grid, Pakistan land mask, calendar and unit handling, regridding."""
import os
import numpy as np
import xarray as xr

from . import config as C


def target_grid():
    lat = np.round(np.arange(C.LAT_MIN, C.LAT_MAX + C.RES / 2, C.RES), 4)
    lon = np.round(np.arange(C.LON_MIN, C.LON_MAX + C.RES / 2, C.RES), 4)
    return lat, lon


def boundary(buffered=True):
    """Pakistan boundary as one shapely geometry (EPSG:4326), from BOUNDARY_FILE,
    buffered by BOUNDARY_BUFFER degrees."""
    import geopandas as gpd
    if os.path.exists(C.BOUNDARY_FILE):
        gdf = gpd.read_file(C.BOUNDARY_FILE)
        gdf = gdf.set_crs(4326) if gdf.crs is None else gdf.to_crs(4326)
    else:
        print(f"{C.BOUNDARY_FILE} not found: using the Natural Earth outline of Pakistan")
        import regionmask
        ne = regionmask.defined_regions.natural_earth_v5_1_2.countries_50
        gdf = ne.to_geodataframe()
        gdf = gdf[gdf.names == "Pakistan"].set_crs(4326)
    geom = gdf.geometry.make_valid().union_all()
    if buffered and C.BOUNDARY_BUFFER:
        geom = geom.buffer(C.BOUNDARY_BUFFER)
    return geom


def pakistan_mask(cache=True):
    """Boolean DataArray (lat, lon): True for cells whose centre is inside the
    (buffered) Pakistan boundary."""
    tag = os.path.splitext(os.path.basename(C.BOUNDARY_FILE))[0]
    path = os.path.join(C.DATA_DIR, f"mask_{tag}_buf{C.BOUNDARY_BUFFER}.nc")
    if cache and os.path.exists(path):
        return xr.open_dataarray(path).astype(bool).load()
    import shapely
    lat, lon = target_grid()
    geom = boundary()
    lon2, lat2 = np.meshgrid(lon, lat)
    inside = shapely.contains_xy(geom, lon2, lat2)
    minx, miny, maxx, maxy = geom.bounds
    if minx < lon[0] or maxx > lon[-1] or miny < lat[0] or maxy > lat[-1]:
        print("WARNING: buffered boundary extends beyond the grid box in config.py "
              f"({minx:.2f}-{maxx:.2f}E, {miny:.2f}-{maxy:.2f}N)")
    m = xr.DataArray(inside, dims=("lat", "lon"), coords={"lat": lat, "lon": lon}, name="pakistan")
    if cache:
        os.makedirs(C.DATA_DIR, exist_ok=True)
        m.astype("int8").to_netcdf(path)
    return m


def provinces(cache=True):
    """GeoDataFrame of Pakistan's provinces/territories (Natural Earth admin-1)."""
    import geopandas as gpd
    path = os.path.join(C.DATA_DIR, "pakistan_admin1.gpkg")
    if cache and os.path.exists(path):
        return gpd.read_file(path)
    urls = ["https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
            "ne_10m_admin_1_states_provinces.geojson",
            "https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_1_states_provinces.zip"]
    for url in urls:
        try:
            gdf = gpd.read_file(url)
            break
        except Exception as e:
            print("could not read", url, e)
    gdf = gdf[gdf["admin"] == "Pakistan"][["name", "geometry"]].copy()
    # Natural Earth still uses pre-2018 names; FATA merged into Khyber Pakhtunkhwa in 2018
    rename = {"Northern Areas": "Gilgit-Baltistan", "K.P.": "Khyber Pakhtunkhwa",
              "F.A.T.A.": "Khyber Pakhtunkhwa", "Baluchistan": "Balochistan", "Sind": "Sindh",
              "F.C.T.": "Islamabad", "Azad Kashmir": "Azad Kashmir", "Punjab": "Punjab"}
    gdf["name"] = gdf["name"].map(lambda n: rename.get(n, n))
    gdf = gdf.dissolve(by="name").reset_index()[["name", "geometry"]]
    if cache:
        os.makedirs(C.DATA_DIR, exist_ok=True)
        gdf.to_file(path, driver="GPKG")
    return gdf


def province_masks(gdf=None):
    """Integer DataArray of province ids on the target grid, plus id->name dict."""
    import regionmask
    gdf = provinces() if gdf is None else gdf
    lat, lon = target_grid()
    regs = regionmask.from_geopandas(gdf, names="name", name="pak_admin1", overlap=False)
    m = regs.mask(lon, lat)
    return m, dict(zip(regs.numbers, regs.names))


# ---------------------------------------------------------------------------
# Calendar: everything is put on a 365-day ("noleap") calendar.
# ---------------------------------------------------------------------------
def to_noleap(da):
    """Convert any CMIP6/ERA5 calendar to noleap (Feb 29 dropped; 360-day
    calendars are stretched with align_on='year' and gaps filled linearly)."""
    cal = da.time.dt.calendar
    if cal == "noleap" or cal == "365_day":
        out = da
    elif cal == "360_day":
        out = da.convert_calendar("noleap", align_on="year", missing=np.nan)
        out = out.interpolate_na("time", limit=3)
    else:
        out = da.convert_calendar("noleap", align_on="date")
    # normalise timestamps to midnight so different sources line up
    out = out.assign_coords(time=out.time.dt.floor("D"))
    return out


def standardise_units(da, var):
    units = da.attrs.get("units", "")
    if var in ("tasmax", "tasmin"):
        if units in ("K", "degK", "kelvin") or float(da.mean()) > 150:
            da = da - 273.15
        da.attrs["units"] = "degC"
    elif var == "pr":
        u = units.replace(" ", "")
        if "s-1" in u or "/s" in u:          # flux, kg m-2 s-1
            da = da * 86400.0
        elif u in ("m", "m/day", "md-1"):    # ERA5 metres of water
            da = da * 1000.0
        da = da.clip(min=0)
        da.attrs["units"] = "mm/day"
    return da


def regrid_to_target(da, method="linear"):
    """Bilinear interpolation of a regular lat/lon field onto the 0.25 deg grid."""
    lat, lon = target_grid()
    if "latitude" in da.dims:
        da = da.rename(latitude="lat", longitude="lon")
    da = da.assign_coords(lon=((da.lon + 180) % 360) - 180).sortby("lon").sortby("lat")
    out = da.interp(lat=lat, lon=lon, method=method)
    # fill any edge NaNs with nearest neighbour
    if bool(out.isel(time=0).isnull().any()):
        near = da.interp(lat=lat, lon=lon, method="nearest")
        out = out.fillna(near)
    return out
