"""STEP 4a - extra per-unit stats: sustained overload (from rows), battery replacement events, recent imbalance trend."""
import os, sys
import numpy as np, pandas as pd, polars as pl
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W, load_devices

dev = load_devices().set_index("device_id")
F = pd.read_csv(os.path.join(W, "unit_features.csv"), index_col=0)
lf = pl.scan_parquet(os.path.join(W, "clean_telemetry.parquet"))
rated = pl.from_pandas(dev[["rated_w"]].reset_index())
x = lf.join(rated.lazy(), on="device_id").with_columns(
    pl.col("timestamp").dt.date().alias("date"), pl.col("timestamp").dt.hour().alias("hour"),
    (pl.col("load_power_w") > pl.col("rated_w")).alias("ov"), (pl.col("load_power_w") > 1.1 * pl.col("rated_w")).alias("ov110"))
per_day = x.group_by(["device_id", "date"]).agg(pl.col("ov").sum().alias("ov_rows")).group_by("device_id").agg(
    (pl.col("ov_rows") >= 6).sum().alias("ov_days_ge30min"), pl.len().alias("days"))
ov = x.group_by("device_id").agg(
    pl.col("ov").sum().alias("ov_rows"), pl.col("ov110").sum().alias("ov110_rows"), pl.len().alias("n"),
    pl.col("load_power_w").quantile(0.99).alias("p99_load_w"), pl.col("load_power_w").quantile(0.999).alias("p999_load_w"),
    pl.col("hour").filter(pl.col("ov")).mode().first().alias("ov_peak_hour"),
    pl.col("fault_code").is_not_null().mean().alias("reports_faults")).join(per_day, on="device_id").collect().to_pandas().set_index("device_id")
ov["ov_share_pct"] = 100 * ov.ov_rows / ov.n
ov["ov_days_pct"] = 100 * ov.ov_days_ge30min / ov.days

d = pl.read_parquet(os.path.join(W, "daily_unit.parquet")).to_pandas(); d["date"] = pd.to_datetime(d.date)
rows = []
for u, g in d.sort_values("date").groupby("device_id"):
    g = g[g.coverage >= 0.5].copy()
    r = {"device_id": u}
    cd = g.cycles.diff(); sd = g.soh.diff()
    rep = g[(cd < -100) & (sd > 1.5)]
    if len(rep):
        dt = rep.date.iloc[0]; r["replaced_on"] = dt.date()
        pre, post = g[g.date < dt], g[g.date >= dt]
        r["dod_before_repl"] = (pre.soc_max - pre.soc_min).mean(); r["dod_after_repl"] = (post.soc_max - post.soc_min).mean()
        r["days_since_repl"] = (g.date.max() - dt).days
        e04 = g[g.e04_rows > 0]
        r["e04_days_before_repl"] = len(e04); r["e04_first"] = e04.date.min().date() if len(e04) else None
    if g.soh.notna().sum() > 60:
        gg = g[g.date >= rep.date.iloc[0]] if len(rep) else g
        if len(gg) > 60:
            r["soh_last"] = gg.soh.iloc[-1]; r["soh_slope_pm_clean"] = np.polyfit(np.arange(len(gg)), gg.soh.values, 1)[0] * 30
            last30, prev = gg.tail(30), gg.iloc[-90:-30]
            r["imb_last30"] = last30.imb_mean.mean(); r["imb_prev60"] = prev.imb_mean.mean()
            r["imb_slope_recent_pm"] = np.polyfit(np.arange(len(gg.tail(90))), gg.tail(90).imb_mean.values, 1)[0] * 30
            r["imb_max_last30"] = last30.imb_max.max()
    rows.append(r)
R = pd.DataFrame(rows).set_index("device_id")
R["months_to_80_soh"] = np.where(R.soh_slope_pm_clean < -0.05, (R.soh_last - 80) / (-R.soh_slope_pm_clean), np.nan)
E = ov.join(R, how="left")
E.to_csv(os.path.join(W, "unit_extra.csv"))
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 100)
print(E[["ov_share_pct", "ov_days_pct", "ov_peak_hour", "p99_load_w", "reports_faults"]].join(dev[["model", "rated_w"]]).round(1).sort_values("ov_days_pct", ascending=False).head(24).to_string())
print(R.dropna(subset=["soh_last"])[["replaced_on", "dod_before_repl", "dod_after_repl", "soh_last", "soh_slope_pm_clean", "months_to_80_soh", "imb_last30", "imb_prev60", "imb_slope_recent_pm"]].round(2).to_string())
