import os, sys
import numpy as np, pandas as pd, polars as pl
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W
pd.set_option("display.width", 280); pd.set_option("display.max_columns", 80); pd.set_option("display.max_rows", 100)
F = pd.read_csv(os.path.join(W, "unit_features.csv"), index_col=0)

print("== HYBRIDS: settings, solar, battery")
c = ["model", "area", "output_priority", "charger_priority", "battery_age_months", "nominal_kwh", "pv_capacity_wp", "pv_yield_kwh_per_kwp_day",
     "pv_cover_pct", "load_kwh_day", "grid_import_kwh_day", "grid_export_kwh_day", "first_full_hour_med", "days_full_before11_pct", "full_day_import_pct", "grid_chg_hours_day"]
print(F[F.system_type == "solar_hybrid"][c].round(2).to_string())
print("\n== HYBRIDS: battery health")
c = ["battery_age_months", "soh_first", "soh_last", "soh_slope_pm", "imb_mean", "imb_max", "imb_slope_pm", "temp_mean", "temp_max", "days_temp_over35_pct",
     "days_temp_over40_pct", "dod_mean", "days_soc_below20_pct", "cycles_pm", "e01_rows", "e03_rows", "e04_rows", "e05_rows", "outage_events", "outage_hours"]
print(F[F.system_type == "solar_hybrid"][c].round(2).to_string())
print("\n== GRID-TIE")
print(F[F.system_type == "grid_tie_solar"][["model", "area", "pv_capacity_wp", "pv_yield_kwh_per_kwp_day", "pv_kwh_day", "grid_import_kwh_day", "grid_export_kwh_day", "outage_events", "outage_hours"]].round(2).to_string())
print("\n== UPS lead-acid: temp / cycles / soc")
print(F[F.system_type == "home_ups"][["model", "battery_age_months", "battery_capacity_ah", "nominal_kwh", "temp_mean", "temp_max", "days_temp_over40_pct", "cycles_first", "cycles_last", "cycles_pm", "load_kwh_day", "load_max_w", "rated_w"]].round(2).to_string())

# what are the load peaks >> rated?  (spike artefact or sustained overload)
lf = pl.scan_parquet(os.path.join(W, "clean_telemetry.parquet"))
for u in ["SV-0011", "SV-0036", "SV-0049", "SV-0025", "SV-0015", "SV-0045"]:
    r = float(F.loc[u, "rated_w"])
    s = lf.filter(pl.col("device_id") == u).select(
        (pl.col("load_power_w") > r).sum().alias("rows_gt_rated"), (pl.col("load_power_w") > 1.1 * r).sum().alias("gt110"),
        (pl.col("fault_code") == "E01").sum().alias("e01"), pl.col("load_power_w").quantile(.99).alias("p99"), pl.col("load_power_w").max().alias("max"),
        pl.col("battery_status").filter(pl.col("load_power_w") > r).mode().first().alias("mode_status")).collect().to_dicts()[0]
    print(u, "rated", r, s)
# overload episodes: E01 rows and what load looks like
e = lf.filter(pl.col("fault_code") == "E01").select("device_id", "timestamp", "load_power_w", "battery_status", "grid_voltage_v", "battery_soc_pct").collect().to_pandas()
e = e.merge(F[["rated_w", "model", "system_type"]], left_on="device_id", right_index=True)
e["load_ratio"] = e.load_power_w / e.rated_w
print("\nE01 rows:", len(e), " load/rated ratio describe:\n", e.load_ratio.describe().round(2).to_string())
print(e.groupby("device_id").agg(n=("load_ratio", "size"), med_ratio=("load_ratio", "median"), hour_mode=("timestamp", lambda s: s.dt.hour.mode().iloc[0])).join(F[["model", "system_type"]]).to_string())
print("hour-of-day of E01:\n", e.timestamp.dt.hour.value_counts().sort_index().to_string())
