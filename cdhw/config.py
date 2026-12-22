"""
Central configuration for the CDHW Pakistan pipeline.

Edit the values here (or override them from the notebook) instead of
changing the other modules.
"""
import os

# ---------------------------------------------------------------------------
# Paths (on Colab these sit on Google Drive so results survive disconnects)
# ---------------------------------------------------------------------------
ROOT = os.environ.get("CDHW_ROOT", "/content/drive/MyDrive/CDHW_Pakistan")
DATA_DIR = os.path.join(ROOT, "data")
RAW_CMIP6_DIR = os.path.join(DATA_DIR, "cmip6_native")    # Pakistan subsets at native GCM grid
ERA5_DIR = os.path.join(DATA_DIR, "era5")
OUT_DIR = os.path.join(ROOT, "outputs")
INDEX_DIR = os.path.join(OUT_DIR, "indices")              # annual CDHW metrics per dataset
EVAL_DIR = os.path.join(OUT_DIR, "evaluation")
FIG_DIR = os.path.join(OUT_DIR, "figures")
TABLE_DIR = os.path.join(OUT_DIR, "tables")

# Google Earth Engine cloud project (needed for ee.Initialize)
GEE_PROJECT = os.environ.get("GEE_PROJECT", "ee-abuhurairah220")

# ---------------------------------------------------------------------------
# Domain: Pakistan, on a regular 0.25 degree grid (cell centres)
# ---------------------------------------------------------------------------
# Your boundary shapefile (zipped). The analysis covers every grid cell whose
# centre lies inside this boundary after buffering it by BOUNDARY_BUFFER degrees.
# If the file is missing, the Natural Earth outline of Pakistan is used instead.
BOUNDARY_FILE = os.path.join(ROOT, "Pak_Boundary.zip")
BOUNDARY_BUFFER = 0.25                 # degrees
LAT_MIN, LAT_MAX = 23.125, 37.625     # cell centres; box covers Pakistan + 0.25 deg buffer with margin
LON_MIN, LON_MAX = 60.375, 78.375
RES = 0.25
BUFFER = 3.0                           # degrees of GCM data kept around the box for interpolation

# ---------------------------------------------------------------------------
# Models and scenarios: 18 models whose Pangeo stores fully cover tasmax/tasmin/pr
# for historical 1985-2014 and SSP1-2.6/2-4.5/3-7.0/5-8.5 2015-2100 (checked
# 2026-12-21). ACCESS-CM2 was dropped: on Pangeo its ssp126 tasmin/pr and ssp585 pr
# only exist for 2201/2251-2300.
# ---------------------------------------------------------------------------
MODELS = {
    "BCC-CSM2-MR": "r1i1p1f1",
    "CMCC-ESM2": "r1i1p1f1",
    "CNRM-CM6-1": "r1i1p1f2",
    "CNRM-ESM2-1": "r1i1p1f2",
    "CanESM5": "r1i1p1f1",
    "EC-Earth3": "r1i1p1f1",
    "EC-Earth3-Veg-LR": "r1i1p1f1",
    "GFDL-ESM4": "r1i1p1f1",
    "INM-CM4-8": "r1i1p1f1",
    "INM-CM5-0": "r1i1p1f1",
    "IPSL-CM6A-LR": "r1i1p1f1",
    "KACE-1-0-G": "r1i1p1f1",
    "MIROC-ES2L": "r1i1p1f2",
    "MIROC6": "r1i1p1f1",
    "MPI-ESM1-2-HR": "r1i1p1f1",
    "MPI-ESM1-2-LR": "r1i1p1f1",
    "MRI-ESM2-0": "r1i1p1f1",
    "NorESM2-MM": "r1i1p1f1",
}
SCENARIOS = ["ssp126", "ssp245", "ssp370", "ssp585"]
VARIABLES = ["tasmax", "tasmin", "pr"]
PANGEO_CATALOG = "https://storage.googleapis.com/cmip6/cmip6-zarr-consolidated-stores.csv"

# ---------------------------------------------------------------------------
# Periods
# ---------------------------------------------------------------------------
BASELINE = (1990, 2014)       # reference climate, bias-correction calibration, thresholds
FUTURE = (2015, 2100)
PERIODS = {
    "near (2026-2050)": (2026, 2050),
    "mid (2051-2075)": (2051, 2075),
    "far (2076-2100)": (2076, 2100),
}
# Bias correction is applied to the future in these blocks (QDM works on
# a block's own distribution, so blocks should be ~25-35 years long).
# They line up with the analysis periods above.
BC_BLOCKS = [(2015, 2050), (2051, 2075), (2076, 2100)]

# ---------------------------------------------------------------------------
# ERA5 (Google Earth Engine)
# ---------------------------------------------------------------------------
ERA5_COLLECTION = "ECMWF/ERA5_LAND/DAILY_AGGR"
ERA5_BANDS = {                         # GEE band -> our name
    "temperature_2m_max": "tasmax",
    "temperature_2m_min": "tasmin",
    "total_precipitation_sum": "pr",
}
ERA5_YEARS = BASELINE

# ---------------------------------------------------------------------------
# Bias correction (MBCn, Cannon 2018)
# ---------------------------------------------------------------------------
MBCN_ITERATIONS = 20
PR_TRACE = 0.05             # mm/day; values below are treated as dry
RANDOM_SEED = 42

# ---------------------------------------------------------------------------
# CDHW definitions
# ---------------------------------------------------------------------------
HW_PERCENTILE = 90          # calendar-day Tmax percentile threshold
HW_WINDOW = 15              # days in the centred window used for the percentile
HW_MIN_DAYS = 3             # minimum consecutive hot days for a heatwave
SPEI_SCALE = 1              # months (SPEI-1)
DROUGHT_THRESHOLD = -1.0    # SPEI <= this is a drought month
CDHW_MIN_DAYS = 3           # minimum consecutive compound days for a CDHW event
SEASON_MONTHS = [3, 4, 5, 6, 7, 8, 9]   # March-September; set to list(range(1, 13)) for full year

# Metrics written for every dataset (annual values per grid cell)
METRICS = {
    "cdhw_freq": "CDHW events per year",
    "cdhw_days": "CDHW days per year",
    "cdhw_maxdur": "Longest CDHW event (days)",
    "cdhw_sev": "CDHW severity (sum of daily heat magnitude x |SPEI|)",
    "hw_freq": "Heatwave events per year",
    "hw_days": "Heatwave days per year",
    "drought_months": f"Drought months per year (SPEI-{SPEI_SCALE} <= {DROUGHT_THRESHOLD:g})",
}


BL = f"{BASELINE[0]}-{BASELINE[1]}"   # label used in figures and tables


def ensure_dirs():
    for d in [RAW_CMIP6_DIR, ERA5_DIR, INDEX_DIR, EVAL_DIR, FIG_DIR, TABLE_DIR]:
        os.makedirs(d, exist_ok=True)
