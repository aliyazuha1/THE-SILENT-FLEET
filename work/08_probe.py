import os, sys
import numpy as np, pandas as pd, polars as pl
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 200)
F = pd.read_csv(os.path.join(W, "unit_features.csv"), index_col=0)
d = pl.read_parquet(os.path.join(W, "daily_unit.parquet")).to_pandas(); d["date"] = pd.to_datetime(d.date); d["m"] = d.date.dt.to_period("M")

print("== HYBRID battery health (compact)")
H = F[F.system_type == "solar_hybrid"]
print(H[["battery_age_months", "soh_first", "soh_last", "soh_slope_pm", "imb_mean", "imb_max", "imb_slope_pm", "temp_mean", "days_temp_over35_pct",
         "days_temp_over40_pct", "dod_mean", "cycles_pm", "e04_rows", "e03_rows"]].round(2).to_string())

print("\n== monthly PV kWh/day for suspicious units")
for u in ["SV-0002", "SV-0018", "SV-0021", "SV-0030"]:
    x = d[d.device_id == u].groupby("m").agg(pv=("pv_kwh", "mean"), imp=("grid_import_kwh", "mean"), soc=("soc_mean", "mean"), ld=("load_kwh", "mean")).round(2)
    print(u, F.loc[u, ["pv_capacity_wp", "output_priority", "charger_priority"]].tolist()); print(x.T.to_string())

print("\n== monthly SOH / imbalance / temp trend for 4 units with worst slopes")
w = H.sort_values("soh_slope_pm").head(4).index.tolist() + H.sort_values("imb_slope_pm", ascending=False).head(3).index.tolist()
for u in dict.fromkeys(w):
    x = d[d.device_id == u].groupby("m").agg(soh=("soh", "last"), imb=("imb_mean", "mean"), t=("temp_mean", "mean"), tmax=("temp_max", "max"), cyc=("cycles", "last")).round(1)
    print(u, x.T.to_string())

print("\n== UPS lead-acid: usage vs age (all)")
U = F[F.system_type == "home_ups"]
print(U[["battery_age_months", "nominal_kwh", "dod_mean", "days_soc_below20_pct", "cycles_pm", "temp_mean", "days_temp_over35_pct", "temp_max", "outage_hours", "outage_ended_empty_pct", "outage_kwh_needed_p90"]].round(2).to_string())
print("\n== lead-acid battery_voltage under load vs soc proxy: mean vbat by system voltage")
print(d.merge(F[["system_type", "system_voltage_v"]], left_on="device_id", right_index=True).query("system_type=='home_ups'").groupby("device_id").vbat_mean.mean().round(2).to_string())
print("\nHybrid grid_chg and settings vs behaviour (setting vs actual)")
print(H[["output_priority", "charger_priority", "grid_chg_hours_day", "full_day_import_pct", "pv_cover_pct"]].round(2).to_string())
