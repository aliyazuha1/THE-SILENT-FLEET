"""STEP 3a - reusable aggregates from clean telemetry: daily_unit.parquet and hourly_unit.parquet.
Energy: readings are instantaneous snapshots, so kWh/day ~= mean(W over day's readings) * 24 / 1000
(unbiased under random missing rows; days with <50% of 288 readings are flagged low_coverage)."""
import os, sys
import polars as pl
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W, load_devices

dev = load_devices()
devpl = pl.from_pandas(dev[["device_id", "area", "system_type", "rated_w", "system_voltage_v", "battery_capacity_ah", "output_priority", "charger_priority"]])
df = pl.read_parquet(os.path.join(W, "clean_telemetry.parquet")).join(devpl, on="device_id")
v, g, pv, ld = pl.col("grid_voltage_v"), pl.col("grid_power_w"), pl.col("pv_power_w").fill_null(0), pl.col("load_power_w")
hr = pl.col("timestamp").dt.hour()
df = df.with_columns(
    pl.col("timestamp").dt.date().alias("date"), hr.alias("hour"),
    (v < 100).alias("cand_out"), ((v >= 100) & (v < 200)).alias("lowv"),
    (g.clip(lower_bound=0)).alias("imp_w"), ((-g).clip(lower_bound=0)).alias("exp_w"),
    # hybrid grid-charging evidence: battery charging, little/no PV, grid supplying more than the load
    ((pl.col("battery_status") == "charging") & (pv < 50) & (g > ld.fill_null(0) + 50) & (v >= 200)).alias("grid_chg"),
    # daytime, battery (nearly) full, yet house is importing from grid
    ((hr >= 9) & (hr < 16) & (pl.col("battery_soc_pct") >= 98) & (g > 100) & (v >= 200)).alias("full_day_import"),
    ((hr >= 9) & (hr < 16) & (pl.col("battery_soc_pct") >= 98)).alias("full_day"),
)
daily = df.group_by(["device_id", "date"]).agg(
    pl.len().alias("n_rows"), (pl.len() / 288).alias("coverage"),
    (ld.mean() * 24 / 1000).alias("load_kwh"), (pv.mean() * 24 / 1000).alias("pv_kwh"),
    (pl.col("imp_w").mean() * 24 / 1000).alias("grid_import_kwh"), (pl.col("exp_w").mean() * 24 / 1000).alias("grid_export_kwh"),
    pl.col("battery_soc_pct").min().alias("soc_min"), pl.col("battery_soc_pct").max().alias("soc_max"),
    pl.col("battery_soc_pct").mean().alias("soc_mean"),
    pl.col("battery_temp_c").max().alias("temp_max"), pl.col("battery_temp_c").mean().alias("temp_mean"),
    pl.col("cell_imbalance_mv").mean().alias("imb_mean"), pl.col("cell_imbalance_mv").max().alias("imb_max"),
    pl.col("battery_soh_pct").last().alias("soh"), pl.col("cycle_count").max().alias("cycles"),
    pl.col("load_power_w").max().alias("load_max_w"),
    (pl.col("fault_code") == "E01").sum().alias("e01_rows"), (pl.col("fault_code") == "E03").sum().alias("e03_rows"),
    (pl.col("fault_code") == "E04").sum().alias("e04_rows"), (pl.col("fault_code") == "E05").sum().alias("e05_rows"),
    (pl.col("fault_code") == "UNK").sum().alias("unk_rows"),
    pl.col("cand_out").sum().alias("out_rows"), pl.col("lowv").sum().alias("lowv_rows"),
    pl.col("grid_chg").sum().alias("grid_chg_rows"), pl.col("full_day_import").sum().alias("full_day_import_rows"),
    pl.col("full_day").sum().alias("full_day_rows"),
    (pl.col("battery_status") == "discharging").sum().alias("dsg_rows"), (pl.col("battery_status") == "charging").sum().alias("chg_rows"),
    pl.col("battery_voltage_v").mean().alias("vbat_mean"),
    pl.col("timestamp").filter((pl.col("hour") >= 6) & (pl.col("hour") < 19) & (pl.col("battery_soc_pct") >= 98)).min().dt.hour().alias("first_full_hour"),
).sort(["device_id", "date"])
daily.write_parquet(os.path.join(W, "daily_unit.parquet"))

hourly = df.group_by(["device_id", "hour"]).agg(
    ld.mean().alias("load_w"), pv.mean().alias("pv_w"), pl.col("imp_w").mean().alias("imp_w"),
    pl.col("cand_out").mean().alias("out_rate"), pl.col("lowv").mean().alias("lowv_rate"),
    pl.col("battery_soc_pct").mean().alias("soc"), (pl.col("fault_code") == "E01").mean().alias("e01_rate")).sort(["device_id", "hour"])
hourly.write_parquet(os.path.join(W, "hourly_unit.parquet"))
print("daily", daily.shape, "hourly", hourly.shape)
print(daily["coverage"].describe())
