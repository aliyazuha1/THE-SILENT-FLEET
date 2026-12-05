import os, sys
import numpy as np, pandas as pd, polars as pl
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 300)
D = r"c:\Users\Aliya\OneDrive\Desktop\SILENT_FLEET_HACKATHON\silent_fleet_data"
dev = pd.read_csv(os.path.join(D, "devices.csv")).set_index("device_id")
lf = pl.scan_parquet(os.path.join(D, "all_devices.parquet"))

print("== parquet overview")
print(lf.select(pl.len().alias("rows"), pl.col("device_id").n_unique().alias("devices"),
                pl.col("timestamp").min().alias("ts_min"), pl.col("timestamp").max().alias("ts_max")).collect())
dups = lf.group_by(["device_id", "timestamp"]).len().filter(pl.col("len") > 1).select(pl.len()).collect().item()
print("duplicate (device,timestamp) keys:", dups)
print("full-row duplicate rows:", lf.select(pl.len()).collect().item() - lf.unique().select(pl.len()).collect().item())
print("timestamps outside May-2025..Apr-2026:",
      lf.filter((pl.col("timestamp") < pl.datetime(2025, 5, 1)) | (pl.col("timestamp") >= pl.datetime(2026, 5, 1))).select(pl.len()).collect().item())
print("timestamps not on 5-min grid:", lf.filter((pl.col("timestamp").dt.minute() % 5 != 0) | (pl.col("timestamp").dt.second() != 0)).select(pl.len()).collect().item())
fw1 = set(dev.index[dev.gateway_fw.astype(str).str.startswith("1.")])
print("fw1 devices present in parquet:", sorted(fw1 & set(lf.select("device_id").unique().collect()["device_id"].to_list())))

print("\n== null counts + min/max per column (parquet = all fw2 units)")
cols = [c for c in lf.collect_schema().names() if c not in ("device_id", "timestamp", "battery_status", "fault_code")]
agg = lf.select([pl.col(c).null_count().alias(f"{c}|nulls") for c in cols] + [pl.col(c).min().alias(f"{c}|min") for c in cols] +
                [pl.col(c).max().alias(f"{c}|max") for c in cols]).collect().to_dicts()[0]
print(pd.DataFrame({c: [agg[f"{c}|nulls"], agg[f"{c}|min"], agg[f"{c}|max"]] for c in cols}, index=["nulls", "min", "max"]).T.to_string())

print("\n== impossible / suspicious value counts (parquet, fw2)")
chk = {
    "soc>100": pl.col("battery_soc_pct") > 100, "soc<0": pl.col("battery_soc_pct") < 0,
    "soc==0": pl.col("battery_soc_pct") == 0,
    "temp<=-40 (sentinel?)": pl.col("battery_temp_c") <= -40, "temp>=60": pl.col("battery_temp_c") >= 60,
    "temp==-40 exactly": pl.col("battery_temp_c") == -40,
    "grid_v==0": pl.col("grid_voltage_v") == 0, "grid_v<150 &>0": (pl.col("grid_voltage_v") < 150) & (pl.col("grid_voltage_v") > 0),
    "grid_v>260": pl.col("grid_voltage_v") > 260,
    "batt_v<=0": pl.col("battery_voltage_v") <= 0, "pv>0 at night(0-4h)": (pl.col("pv_power_w") > 0) & (pl.col("timestamp").dt.hour() < 4),
    "load_w<0": pl.col("load_power_w") < 0, "pv<0": pl.col("pv_power_w") < 0,
    "soh>100": pl.col("battery_soh_pct") > 100, "cell_imb>150": pl.col("cell_imbalance_mv") > 150,
}
res = lf.select([c.sum().alias(k) for k, c in chk.items()]).collect().to_dicts()[0]
print(pd.Series(res).to_string())

print("\n== value domains")
print(lf.group_by("battery_status").len().sort("len", descending=True).collect())
print(lf.group_by("fault_code").len().sort("len", descending=True).collect())
print("null battery_status by unit type:")
nb = lf.group_by("device_id").agg(pl.col("battery_status").is_null().sum().alias("null_status"), pl.len().alias("n")).collect().to_pandas().set_index("device_id")
print(nb.join(dev[["system_type"]]).groupby("system_type")[["null_status", "n"]].sum())
fc = lf.group_by("device_id").agg(pl.col("fault_code").is_null().sum().alias("null_fault"), pl.len().alias("n")).collect().to_pandas().set_index("device_id")
fc = fc.join(dev[["system_type", "model", "battery_chemistry"]])
print("\nnull fault_code share per model (models that never report faults):")
print(fc.groupby("model").apply(lambda g: round(g.null_fault.sum() / g.n.sum(), 3)).to_string())

print("\n== soc sentinel / suspicious by unit (count soc>100, temp==-40)")
sus = lf.group_by("device_id").agg((pl.col("battery_soc_pct") > 100).sum().alias("soc_gt100"), (pl.col("battery_temp_c") == -40).sum().alias("temp_m40"),
                                   (pl.col("grid_voltage_v") == 0).sum().alias("gv_zero"), pl.col("grid_voltage_v").filter(pl.col("grid_voltage_v") > 0).min().alias("gv_min_pos")).collect().to_pandas().set_index("device_id")
print(sus[(sus.soc_gt100 > 0) | (sus.temp_m40 > 0)].join(dev[["system_type"]]).to_string())
print("units with any grid_v==0:", int((sus.gv_zero > 0).sum()), "/", len(sus), "| total zero rows:", int(sus.gv_zero.sum()))

print("\n== big time gaps in parquet (>1h) per unit")
g = lf.sort(["device_id", "timestamp"]).with_columns((pl.col("timestamp") - pl.col("timestamp").shift(1).over("device_id")).dt.total_minutes().alias("gap_min"))
big = g.filter(pl.col("gap_min") > 60).select("device_id", "timestamp", "gap_min").collect().to_pandas()
print(big.groupby("device_id").gap_min.agg(["count", "max"]).sort_values("max", ascending=False).head(15).to_string())
print("\nrows where gap_min>60 sample:\n", big.sort_values("gap_min", ascending=False).head(8).to_string())
