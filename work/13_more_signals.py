"""STEP 4b - extra signals: PV peak ratio, recent E04, SOC at outage start, outage timing, area ANOVA. -> work/unit_signals.csv"""
import os, sys
import numpy as np, pandas as pd, polars as pl
from scipy import stats
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W, load_devices
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 100)
dev = load_devices().set_index("device_id")
lf = pl.scan_parquet(os.path.join(W, "clean_telemetry.parquet"))

pv = (lf.filter(pl.col("pv_power_w").is_not_null()).group_by("device_id")
      .agg(pl.col("pv_power_w").quantile(0.995).alias("pv_p995_w")).collect().to_pandas().set_index("device_id"))
pv["pv_p995_ratio"] = pv.pv_p995_w / dev.pv_capacity_wp.replace(0, np.nan).reindex(pv.index)
d = pl.read_parquet(os.path.join(W, "daily_unit.parquet")).to_pandas(); d["date"] = pd.to_datetime(d.date)
last = d.date.max()
sig = pv.copy()
sig["e04_last60d"] = d[(d.date > last - pd.Timedelta(days=60))].groupby("device_id").e04_rows.sum()
sig["imb_max_last30"] = d[(d.date > last - pd.Timedelta(days=30))].groupby("device_id").imb_max.max()
sig["imb_max_last14"] = d[(d.date > last - pd.Timedelta(days=14))].groupby("device_id").imb_max.max()
ev = pl.read_parquet(os.path.join(W, "events_grid_interruption.parquet")).to_pandas()
k = ev[ev.confidence.isin(["HIGH", "MEDIUM"])]
sig["outage_soc_start_mean"] = k.groupby("device_id").soc_start.mean()
sig["outage_night_share"] = k.groupby("device_id").start_hour.apply(lambda s: ((s >= 18) | (s < 6)).mean())
sig["outage_evening_share"] = k.groupby("device_id").start_hour.apply(lambda s: ((s >= 18) & (s < 23)).mean())
sig["outage_battery_dsg_share"] = k.groupby("device_id").dsg_share.mean()
sig.to_csv(os.path.join(W, "unit_signals.csv"))

# Is Bengaluru one market?  Between-area vs within-area variation in outage burden (HIGH+MEDIUM events), per unit
F = pd.read_csv(os.path.join(W, "unit_features.csv"), index_col=0)
F["outage_hours"] = F.outage_hours.fillna(0); F["outage_events"] = F.outage_events.fillna(0)
for col in ["outage_hours", "outage_events", "outage_median_min"]:
    groups = [g[col].dropna().values for _, g in F.groupby("area")]
    H, p = stats.kruskal(*groups)
    grand = F[col].mean(); ss_b = sum(len(g) * (g.mean() - grand) ** 2 for g in groups); ss_t = ((F[col] - grand) ** 2).sum()
    print(f"{col}: Kruskal-Wallis H={H:.1f} p={p:.2g} | eta^2 (area explains) = {ss_b / ss_t:.2f}")
# permutation check on eta^2 for outage_hours
rng = np.random.default_rng(0); obs = None
def eta(v, lab):
    gm = v.mean(); s = 0
    for l in np.unique(lab): s += (lab == l).sum() * (v[lab == l].mean() - gm) ** 2
    return s / ((v - gm) ** 2).sum()
v, lab = F.outage_hours.values, F.area.values
obs = eta(v, lab); perm = np.array([eta(v, rng.permutation(lab)) for _ in range(5000)])
print("permutation p (outage_hours eta^2):", (perm >= obs).mean(), "obs", round(obs, 3), "perm95", round(np.quantile(perm, .95), 3))
print("\nsignals sample:\n", sig.round(2).head(8).to_string())
print("\nunits with imbalance spike last 30d >=80 mV:", sig[sig.imb_max_last30 >= 80].index.tolist(), "| E04 in last 60d:", sig[sig.e04_last60d > 0].index.tolist())
print("pv p995 ratio low (<0.7):\n", sig[sig.pv_p995_ratio < 0.7][["pv_p995_w", "pv_p995_ratio"]].round(2).to_string())
