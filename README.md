# CDHW Pakistan: compound drought–heatwave events from CMIP6

This Python pipeline computes compound drought–heatwave (CDHW) events over Pakistan. It uses raw CMIP6 data from the Pangeo Google Cloud archive and ERA5-Land from Google Earth Engine. The full analysis runs on both **raw** and **bias-corrected (MBCn)** model data.

## How to run (Google Colab)
1. Copy the `cdhw/` folder to Google Drive at `MyDrive/CDHW_Pakistan/code/cdhw`, and your boundary shapefile zip to `MyDrive/CDHW_Pakistan/Pak_Boundary.zip`.
2. Open `CDHW_Pakistan.ipynb` in Colab and set your Earth Engine project id in the setup cell.
3. Run the cells from top to bottom. Every step saves to Drive and skips work that's already done, so after a disconnect you just run it again.

| Step | What it does | Time on free Colab |
|---|---|---|
| 1 | ERA5-Land 1990–2014 from GEE (Tmax, Tmin, precip, averaged to 0.25°) | 10–20 min |
| 2 | Pangeo CMIP6: 18 models × (historical + 4 SSPs) × 3 variables, Pakistan subset | 1–2 h |
| 3 | Regrid to 0.25°, MBCn bias correction, CDHW metrics (raw + bias-corrected) | about 10 min per model, about 3 h total, peak RAM about 10 GB (use `bc_workers=1` if it runs out) |
| 4 | Evaluation vs ERA5-Land | 1–2 min |
| 5 | Maps, time series, province charts, tables | 5–10 min |

## Data
* **Models (18, all with daily tasmax/tasmin/pr covering 1990-2014 and 2015-2100 for SSP1-2.6, SSP2-4.5, SSP3-7.0 and SSP5-8.5 on Pangeo):**
  BCC-CSM2-MR, CMCC-ESM2, CNRM-CM6-1, CNRM-ESM2-1, CanESM5, EC-Earth3, EC-Earth3-Veg-LR, GFDL-ESM4, INM-CM4-8, INM-CM5-0, IPSL-CM6A-LR, KACE-1-0-G, MIROC-ES2L, MIROC6, MPI-ESM1-2-HR, MPI-ESM1-2-LR, MRI-ESM2-0, NorESM2-MM. One member per model (r1i1p1f1, or r1i1p1f2 for the CNRM, MIROC-ES2L models).
  Left out because they have gaps on Pangeo: ACCESS-CM2 (ssp126 tasmin/pr and ssp585 pr only cover 2201/2251-2300), ACCESS-ESM1-5, FGOALS-g3, GISS-E2-1-G, NorESM2-LM, TaiESM1, UKESM1-0-LL.
* **Reference:** ERA5-Land daily aggregates (`ECMWF/ERA5_LAND/DAILY_AGGR`), averaged from 0.1° to 0.25° in Earth Engine.
* **Domain:** your boundary `MyDrive/CDHW_Pakistan/Pak_Boundary.zip`, buffered by 0.25° (`BOUNDARY_BUFFER` in `config.py`); every 0.25° cell whose centre falls inside is analysed (about 1,565 cells with the Natural Earth outline). Province outlines/statistics use Natural Earth admin-1.
* **Grid:** 0.25°. GCMs are interpolated bilinearly. All calendars are converted to 365-day (Feb 29 is dropped, and 360-day models are stretched).

## Methods
* **Bias correction:** MBCn (Cannon 2018) for each calendar month, calibrated on ERA5-Land 1990–2014. It applies univariate QDM (additive for temperature, multiplicative for precipitation, so model trends are preserved) plus multivariate rank shuffling, which keeps the observed Tmax–Tmin–precipitation dependence. The future is corrected in blocks of 2015–2050, 2051–2075 and 2076–2100. A univariate QDM-only option is also available (`bc_method='qdm'`).
* **Heatwave:** at least 3 consecutive days with Tmax above the calendar-day 90th percentile (15-day window, 1990–2014 baseline of the same dataset).
* **Drought:** SPEI-1 ≤ −1 (monthly water balance; scale set by `SPEI_SCALE` in `config.py`). PET uses Hargreaves–Samani, and each calendar month gets a generalised-logistic L-moment fit over 1990–2014, as in the SPEI R package.
* **CDHW:** heatwave days that fall in drought months. An event is at least 3 consecutive such days.
* **Severity:** sum over CDHW days of heat magnitude × |SPEI-1|. Heat magnitude is (Tmax − T25)/(T75 − T25), using the 25th and 75th percentiles of baseline annual-maximum Tmax (Russo et al. 2015).
* **Season:** March–September. Set `SEASON_MONTHS` in `config.py` to change it.
* **Periods:** baseline 1990–2014; near 2026–2050; mid 2051–2075; far 2076–2100.
* **Ensemble:** median across models. Stippling marks cells where at least 80% of models agree on the sign of change. Shading shows the 10th–90th model percentiles.

## Outputs (on Drive under `CDHW_Pakistan/outputs/`)
* `indices/era5_cdhw.nc`, `indices/<model>_<ssp>_<raw|bc>.nc`: annual grids of `cdhw_freq`, `cdhw_days`, `cdhw_maxdur`, `cdhw_sev`, `hw_freq`, `hw_days`, `drought_months`
* `evaluation/skill_by_model_metric.csv`, `evaluation/model_ranking.csv`
* `figures/`: evaluation heatmaps, Taylor diagrams, baseline maps, change maps (4 SSPs × 3 periods), absolute maps, time series, province bar charts, raw vs bias-corrected box plots
* `tables/`: Pakistan-mean values and province changes (median, p10, p90)

## Code layout
`cdhw/config.py` (all settings) · `grid.py` (grid, mask, provinces, calendars) · `data_era5.py` · `data_cmip6.py` · `bc.py` (QDM/MBCn) · `indices.py` (heatwave, SPEI, CDHW) · `pipeline.py` · `analysis.py` · `evaluate.py` · `plots.py`

## Key references
Cannon (2018) Clim Dyn 50:31–49 · Cannon et al. (2015) J Clim 28:6938 · Vicente-Serrano et al. (2010) J Clim 23:1696 · Beguería et al. (2014) Int J Climatol 34:3001 · Russo et al. (2015) Environ Res Lett 10:124003 · Mukherjee & Mishra (2021) Geophys Res Lett 48:e2020GL090617
