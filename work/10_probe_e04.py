import os, sys
import pandas as pd, polars as pl
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W
pd.set_option("display.width", 200)
lf = pl.scan_parquet(os.path.join(W, "clean_telemetry.parquet"))
x = lf.filter(pl.col("cell_imbalance_mv").is_not_null()).with_columns((pl.col("cell_imbalance_mv") // 10 * 10).alias("b")).group_by("b").agg(
    pl.len().alias("n"), (pl.col("fault_code") == "E04").mean().alias("p_E04")).sort("b").collect().to_pandas()
print("E04 share by imbalance bucket (mV):\n", x.round(3).to_string())
print("\nE03 rows: soc distribution + status")
e3 = lf.filter(pl.col("fault_code") == "E03").select("battery_soc_pct", "battery_status", "grid_voltage_v", "load_power_w").collect().to_pandas()
print(e3.battery_soc_pct.describe().round(1).to_string()); print(e3.battery_status.value_counts().to_string()); print("grid_v<100 share:", round((e3.grid_voltage_v < 100).mean(), 3))
print("\nSOC at the start of E03 episodes vs soc distribution during outages by unit-type (hybrid) ...")
ev = pl.read_parquet(os.path.join(W, "events_grid_interruption.parquet")).to_pandas()
print(ev.groupby("system_type").agg(n=("rows", "size"), e03_events=("e03_share", lambda s: (s > 0).sum()), soc_min_mean=("soc_min", "mean"), soc_start_mean=("soc_start", "mean")).round(2).to_string())
t = ev[ev.e03_share > 0].groupby("device_id").agg(n=("rows", "size"), dur_med=("duration_min_est", "median"), soc_start=("soc_start", "mean"), load=("load_mean_w", "mean"), pv=("pv_mean_w", "mean"), start_hr=("start_hour", lambda s: s.mode().iloc[0]))
print(t.round(1).to_string())
