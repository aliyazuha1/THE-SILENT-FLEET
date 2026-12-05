"""Exploration (read-only) of grid voltage behaviour on clean data, to define outage / low-voltage evidence rules."""
import os, sys
import polars as pl, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W, load_devices
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 200)

dev = load_devices().set_index("device_id")
lf = pl.scan_parquet(os.path.join(W, "clean_telemetry.parquet"))
v = pl.col("grid_voltage_v")
bands = (lf.with_columns(
    pl.when(v == 0).then(pl.lit("a_zero")).when(v < 10).then(pl.lit("b_0-10"))
    .when(v < 100).then(pl.lit("c_10-100")).when(v < 150).then(pl.lit("d_100-150"))
    .when(v < 180).then(pl.lit("e_150-180")).when(v < 200).then(pl.lit("f_180-200")).otherwise(pl.lit("g_200+")).alias("band"))
)
t = bands.group_by(["device_id", "band"]).len().collect().to_pandas().pivot(index="device_id", columns="band", values="len").fillna(0).astype(int)
t = t.join(dev[["system_type", "area", "gateway_fw"]])
print("== rows per voltage band per unit")
print(t.to_string())
print("\n== band totals by system_type")
print(t.groupby("system_type")[[c for c in t.columns if c[1] == "_"]].sum().to_string())

print("\n== what does each band look like? (all units)")
prof = bands.group_by("band").agg(
    pl.len().alias("n"), (pl.col("grid_power_w") == 0).mean().alias("p_gridW=0"), pl.col("grid_power_w").mean().alias("gridW_mean"),
    pl.col("pv_power_w").mean().alias("pv_mean"), pl.col("load_power_w").mean().alias("load_mean"),
    (pl.col("battery_status") == "discharging").mean().alias("p_dsg"), (pl.col("battery_status") == "charging").mean().alias("p_chg"),
    pl.col("fault_code").is_in(["E05"]).mean().alias("p_E05"), pl.col("fault_code").is_in(["E03"]).mean().alias("p_E03"),
    pl.col("battery_soc_pct").mean().alias("soc_mean")).sort("band").collect().to_pandas()
print(prof.round(3).to_string())

print("\n== run-length of consecutive low-voltage rows (v<100 incl zero) per unit: event count and duration (5-min rows)")
ev = (lf.sort(["device_id", "timestamp"]).with_columns((v < 100).alias("low")).with_columns(
    ((pl.col("low") != pl.col("low").shift(1).over("device_id")) | (pl.col("gap_before_min") > 5.5) | pl.col("gap_before_min").is_null()).cum_sum().over("device_id").alias("run"))
    .filter(pl.col("low")).group_by(["device_id", "run"]).agg(pl.len().alias("rows"), pl.col("timestamp").min().alias("start"),
        pl.col("grid_voltage_v").max().alias("vmax"), (pl.col("grid_power_w") == 0).mean().alias("gridW0"),
        (pl.col("battery_status") == "discharging").mean().alias("dsg"), pl.col("pv_power_w").mean().alias("pv"))).collect().to_pandas()
print("events:", len(ev), " | rows:", ev.rows.sum())
print(ev.rows.describe().round(1).to_string())
print("event length distribution (rows):\n", ev.rows.clip(upper=30).value_counts().sort_index().to_string())
print("\nevents per system_type:\n", ev.join(dev[["system_type"]], on="device_id").groupby("system_type").rows.agg(["count", "sum", "median"]).to_string())
print("\nevents by unit (top):\n", ev.groupby("device_id").rows.agg(["count", "sum", "median", "max"]).join(dev[["system_type", "area", "gateway_fw"]]).sort_values("count", ascending=False).head(25).to_string())
ev.to_csv(os.path.join(W, "tmp_lowv_events.csv"), index=False)
