import os, sys
import numpy as np, pandas as pd, polars as pl
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 200)
F = pd.read_csv(os.path.join(W, "unit_features.csv"), index_col=0)
d = pl.read_parquet(os.path.join(W, "daily_unit.parquet")).to_pandas(); d["date"] = pd.to_datetime(d.date)
H = d[d.device_id.isin(F[F.system_type == "solar_hybrid"].index)].sort_values(["device_id", "date"])
H["cyc_diff"] = H.groupby("device_id").cycles.diff(); H["soh_diff"] = H.groupby("device_id").soh.diff()
print("== cycle counter drops / SOH jumps (battery replacement candidates)")
print(H[(H.cyc_diff < -5) | (H.soh_diff > 1.5)][["device_id", "date", "cycles", "cyc_diff", "soh", "soh_diff", "imb_mean"]].to_string())
print("\n== E04 rows by month for units with E04")
for u in H[H.e04_rows > 0].device_id.unique():
    x = H[H.device_id == u].set_index("date")
    print(u, "E04 rows first/last date:", x[x.e04_rows > 0].index.min().date(), x[x.e04_rows > 0].index.max().date(),
          "| imb_mean before/after:", x.imb_mean.iloc[:60].mean().round(1), x.imb_mean.iloc[-60:].mean().round(1), "| soh first/last", x.soh.iloc[0], x.soh.iloc[-1])
print("\n== cross-section: what drives SOH slope? (hybrids, excluding replaced units)")
rep = {"SV-0004", "SV-0035", "SV-0054"}
X = F[(F.system_type == "solar_hybrid") & (~F.index.isin(rep))]
cols = ["soh_slope_pm", "imb_slope_pm", "dod_mean", "cycles_pm", "temp_mean", "days_temp_over35_pct", "temp_max", "days_soc_below20_pct", "battery_age_months", "e03_rows", "e01_rows", "grid_chg_hours_day"]
print(X[cols].corr()[["soh_slope_pm", "imb_slope_pm"]].round(2).to_string())
print(X[["soh_slope_pm", "imb_slope_pm", "dod_mean", "cycles_pm", "temp_mean", "days_temp_over35_pct", "e03_rows", "output_priority", "charger_priority", "model"]].sort_values("soh_slope_pm").round(2).to_string())
print("\n== DoD distribution: per-day depth of discharge (soc_max - soc_min) for hybrids, share of days >80% / >50%")
Z = H.assign(dod=H.soc_max - H.soc_min)
print(Z.groupby("device_id").dod.agg(med="median", p_gt50=lambda s: (s > 50).mean(), p_gt80=lambda s: (s > 80).mean()).round(2).to_string())
print("\n== lead-acid: daily soc range / temp / charging shape - are there any distinguishing signals (UPS)?")
Uu = d[d.device_id.isin(F[F.system_type == "home_ups"].index)]
Uu = Uu.assign(dod=Uu.soc_max - Uu.soc_min)
print(Uu.groupby("device_id").agg(dod_med=("dod", "median"), dod_p90=("dod", lambda s: s.quantile(.9)), soc_mean=("soc_mean", "mean"), soc_min_min=("soc_min", "min"),
                                    tmax_p95=("temp_max", lambda s: s.quantile(.95)), imb=("imb_mean", "mean")).round(1).to_string())
