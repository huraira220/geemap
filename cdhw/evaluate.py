"""Evaluate historical (baseline period) model CDHW statistics against ERA5-Land, raw vs bias-corrected."""
import os
import numpy as np
import pandas as pd
import xarray as xr
import matplotlib.pyplot as plt

from . import config as C
from .analysis import era5, available_models, area_mean

HIST_SSP = "ssp245"   # the 1985-2014 part is identical in every SSP file


def _clim(path, metric):
    return xr.open_dataset(path)[metric].sel(year=slice(*C.BASELINE)).mean("year").load()


def skill_table(metrics=None):
    metrics = metrics or list(C.METRICS)
    e = era5()
    rows = []
    for version in ("raw", "bc"):
        for m in available_models(version):
            path = os.path.join(C.INDEX_DIR, f"{m}_{HIST_SSP}_{version}.nc")
            for met in metrics:
                obs = e[met].mean("year")
                mod = _clim(path, met)
                ok = np.isfinite(obs.values) & np.isfinite(mod.values)
                w = np.cos(np.deg2rad(obs.lat.values))[:, None] * np.ones_like(obs.values)
                o, s, w = obs.values[ok], mod.values[ok], w[ok]
                om, sm = np.average(o, weights=w), np.average(s, weights=w)
                so = np.sqrt(np.average((o - om) ** 2, weights=w))
                ss = np.sqrt(np.average((s - sm) ** 2, weights=w))
                r = np.average((o - om) * (s - sm), weights=w) / (so * ss + 1e-12)
                rows.append({
                    "model": m, "version": version, "metric": met,
                    "obs_mean": om, "model_mean": sm, "bias": sm - om,
                    "pct_bias": 100 * (sm - om) / om if om else np.nan,
                    "rmse": np.sqrt(np.average((s - o) ** 2, weights=w)),
                    "pattern_corr": r, "std_ratio": ss / so if so else np.nan,
                    "crmse": np.sqrt(np.average(((s - sm) - (o - om)) ** 2, weights=w)),
                })
    df = pd.DataFrame(rows)
    # normalised RMSE (by ERA5 spatial mean) and overall ranking per version
    df["nrmse"] = df.rmse / df.obs_mean.abs().replace(0, np.nan)
    rank = (df.groupby(["version", "metric"]).nrmse.rank()
            .groupby([df.version, df.model]).mean().rename("mean_rank").reset_index())
    os.makedirs(C.EVAL_DIR, exist_ok=True)
    df.to_csv(os.path.join(C.EVAL_DIR, "skill_by_model_metric.csv"), index=False)
    rank.sort_values(["version", "mean_rank"]).to_csv(
        os.path.join(C.EVAL_DIR, "model_ranking.csv"), index=False)
    return df, rank


def plot_skill_heatmap(df, stat="nrmse"):
    versions = ["raw", "bc"]
    fig, axes = plt.subplots(1, 2, figsize=(14, 0.38 * df.model.nunique() + 2), sharey=True)
    piv = {v: df[df.version == v].pivot(index="model", columns="metric", values=stat) for v in versions}
    if stat == "pattern_corr":
        cmap, vmin, vmax = "viridis", 0.0, 1.0
    else:
        cmap, vmin = "viridis_r", 0.0
        vmax = np.nanpercentile(np.concatenate([p.values.ravel() for p in piv.values()]), 95)
    for ax, v in zip(axes, versions):
        p = piv[v].reindex(columns=list(C.METRICS))
        im = ax.imshow(p.values, cmap=cmap, vmin=vmin, vmax=vmax, aspect="auto")
        ax.set_xticks(range(p.shape[1]), p.columns, rotation=45, ha="right")
        ax.set_yticks(range(p.shape[0]), p.index)
        ax.set_title({"raw": "Raw CMIP6", "bc": "Bias-corrected (MBCn)"}[v])
        for i in range(p.shape[0]):
            for j in range(p.shape[1]):
                if np.isfinite(p.values[i, j]):
                    ax.text(j, i, f"{p.values[i, j]:.2f}", ha="center", va="center", fontsize=7,
                            color="white" if (p.values[i, j] > (vmin + vmax) / 2) == (stat != "pattern_corr")
                            else "black")
    fig.colorbar(im, ax=axes, shrink=0.8, label=f"{stat.upper()} vs ERA5-Land ({C.BL})")
    path = os.path.join(C.FIG_DIR, f"eval_heatmap_{stat}.png")
    fig.savefig(path, dpi=200, bbox_inches="tight")
    return path


def taylor_diagram(df, metric="cdhw_days"):
    """Taylor diagram: normalised std vs pattern correlation, raw (o) and bias-corrected (^)."""
    d = df[df.metric == metric]
    fig = plt.figure(figsize=(7, 6))
    ax = fig.add_subplot(111, projection="polar")
    ax.set_thetamin(0)
    ax.set_thetamax(90)
    rmax = max(2.0, float(np.nanmax(d.std_ratio)) * 1.1)
    ax.set_rlim(0, rmax)
    corr_ticks = np.array([0, .2, .4, .6, .8, .9, .95, .99, 1])
    ax.set_thetagrids(np.degrees(np.arccos(corr_ticks)), [f"{c:g}" for c in corr_ticks])
    models = sorted(d.model.unique())
    cmap = plt.get_cmap("tab20", len(models))
    for i, m in enumerate(models):
        for v, mk in (("raw", "o"), ("bc", "^")):
            row = d[(d.model == m) & (d.version == v)]
            if len(row):
                r = float(np.clip(row.pattern_corr.iloc[0], 0, 1))
                ax.plot(np.arccos(r), float(row.std_ratio.iloc[0]), mk, color=cmap(i),
                        label=m if v == "raw" else None, ms=7, mec="k", mew=0.4)
    ax.plot(0, 1, "k*", ms=14, label="ERA5-Land")
    t = np.linspace(0, np.pi / 2, 100)
    ax.plot(t, np.ones_like(t), "k--", lw=0.7)
    ax.set_title(f"Taylor diagram: {C.METRICS[metric]}\n(circle = raw, triangle = bias-corrected)",
                 fontsize=10)
    ax.legend(loc="upper left", bbox_to_anchor=(1.05, 1), fontsize=7)
    path = os.path.join(C.FIG_DIR, f"eval_taylor_{metric}.png")
    fig.savefig(path, dpi=200, bbox_inches="tight")
    return path


def baseline_maps(metric="cdhw_days"):
    """ERA5 vs raw ensemble median vs bias-corrected ensemble median, baseline period."""
    from .plots import draw_map
    e = era5()[metric].mean("year")
    fields = {"ERA5-Land": e}
    for v, lab in (("raw", "Raw CMIP6 ensemble median"), ("bc", "Bias-corrected ensemble median")):
        clims = [_clim(os.path.join(C.INDEX_DIR, f"{m}_{HIST_SSP}_{v}.nc"), metric)
                 for m in available_models(v)]
        fields[lab] = xr.concat(clims, "model").median("model")
    vmax = float(np.nanpercentile(np.concatenate([f.values.ravel() for f in fields.values()]), 98))
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.2))
    for ax, (lab, f) in zip(axes, fields.items()):
        im = draw_map(ax, f, cmap="YlOrRd", vmin=0, vmax=vmax, title=lab)
    fig.colorbar(im, ax=axes, shrink=0.8, label=f"{C.METRICS[metric]}, {C.BL} mean")
    path = os.path.join(C.FIG_DIR, f"eval_baseline_maps_{metric}.png")
    fig.savefig(path, dpi=200, bbox_inches="tight")
    return path


def run_evaluation():
    os.makedirs(C.FIG_DIR, exist_ok=True)
    df, rank = skill_table()
    paths = [plot_skill_heatmap(df, "nrmse"), plot_skill_heatmap(df, "pattern_corr")]
    for met in ("cdhw_days", "cdhw_freq", "cdhw_sev"):
        paths.append(taylor_diagram(df, met))
        paths.append(baseline_maps(met))
    plt.close("all")
    return df, rank, paths
