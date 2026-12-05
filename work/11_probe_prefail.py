import os, sys
import numpy as np, pandas as pd, polars as pl
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40)
d = pl.read_parquet(os.path.join(W, "daily_unit.parquet")).to_pandas(); d["date"] = pd.to_datetime(d.date)
F = pd.read_csv(os.path.join(W, "unit_features.csv"), index_col=0)
onset = {"SV-0004": "2026-01-08", "SV-0035": "2025-08-17", "SV-0054": "2025-10-02", "SV-0037": "2025-11-05"}
for u, o in onset.items():
    x = d[d.device_id == u].set_index("date")
    o = pd.Timestamp(o)
    pre = x[(x.index < o)]
    w = pre.resample("14D").agg({"imb_mean": "mean", "imb_max": "max", "temp_mean": "mean", "temp_max": "max", "soh": "last", "soc_min": "mean", "cycles": "last"}).round(1)
    print(u, "E04 onset", o.date(), "| rows before onset:", len(pre), "| install date", F.loc[u, "battery_install_date"], "| soc_max-soc_min mean", (pre.soc_max - pre.soc_min).mean().round(1))
    print(w.tail(8).T.to_string())
    print("  E04 days:", int((x.e04_rows > 0).sum()), "| max imb during E04:", x.imb_max.max())
# compare population: healthy hybrid imbalance trajectories at same horizon?  Peak imbalance (max of daily max) by unit
H = d[d.device_id.isin(F[F.system_type == "solar_hybrid"].index)]
print("\nunits where daily imb_max exceeded 100mV:", sorted(H[H.imb_max > 100].device_id.unique()))
print("last-30d imb_mean / 2nd-half slope per hybrid (candidates):")
r = []
for u, g in H.groupby("device_id"):
    g = g.sort_values("date"); g = g[g.date >= "2026-01-01"] if u not in onset else g[g.date >= g.date.max() - pd.Timedelta(days=90)]
    last = g[g.date >= g.date.max() - pd.Timedelta(days=30)]
    s = np.polyfit(np.arange(len(g)), g.imb_mean.values, 1)[0] * 30 if len(g) > 30 else np.nan
    r.append((u, round(last.imb_mean.mean(), 1), round(s, 2), round(last.soh.iloc[-1], 1), round(last.temp_max.max(), 1)))
print(pd.DataFrame(r, columns=["unit", "imb_last30", "imb_slope_pm_recent", "soh_last", "tmax_last30"]).sort_values("imb_last30", ascending=False).head(12).to_string(index=False))
