import os, glob, sys
import numpy as np, pandas as pd, polars as pl
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 300)
D = r"c:\Users\Aliya\OneDrive\Desktop\SILENT_FLEET_HACKATHON\silent_fleet_data"
dev = pd.read_csv(os.path.join(D, "devices.csv")).set_index("device_id")
lf = pl.scan_parquet(os.path.join(D, "all_devices.parquet"))

print("== 2000-01-01 style timestamps in parquet")
bad = lf.filter((pl.col("timestamp") < pl.datetime(2025, 5, 1)) | (pl.col("timestamp") >= pl.datetime(2026, 5, 1))).collect().to_pandas()
print(bad.timestamp.dt.date.value_counts().head(5).to_string(), "\nunits:", bad.device_id.nunique())
print(bad.head(3).to_string())

print("\n== grid_voltage tiny positives (3.0..) vs 0 vs normal: histogram buckets (parquet)")
gv = lf.select(pl.col("grid_voltage_v")).collect().to_pandas().grid_voltage_v
print(pd.cut(gv, [-1, 0.01, 10, 100, 150, 180, 200, 250]).value_counts().sort_index().to_string())

print("\n== sign convention check on fw2 (parquet): mean current by status")
print(lf.group_by("battery_status").agg(pl.col("battery_current_a").mean().alias("mean_A"), pl.col("battery_current_a").median().alias("med_A")).collect().to_pandas().to_string())

print("\n== during grid_v==0 (outage candidates) in parquet: what do other fields say?")
o = lf.filter(pl.col("grid_voltage_v") == 0).select("battery_status", "grid_power_w", "load_power_w", "fault_code").collect().to_pandas()
print(o.battery_status.value_counts(dropna=False).to_string(), "\n", o.fault_code.value_counts(dropna=False).to_string(), "\ngrid_power_w==0 share:", round((o.grid_power_w == 0).mean(), 3))
print("\nvoltage 3.0-5 spike rows: status/load sample")
sp = lf.filter((pl.col("grid_voltage_v") > 0) & (pl.col("grid_voltage_v") < 10)).collect().to_pandas()
print(len(sp)); print(sp.head(5).to_string())

print("\n== fw1 raw files")
old_ids = dev.index[dev.gateway_fw.astype(str).str.startswith("1.")]
frames = [pd.read_csv(os.path.join(D, "telemetry", f"{i}.csv")).assign(f=i) for i in old_ids]
o1 = pd.concat(frames)
print("rows", len(o1), "| unit col sample:", o1.unit.unique()[:5], "| ts dtype:", o1.ts.dtype)
print("ts range:", pd.to_datetime(o1.ts.min(), unit="s"), pd.to_datetime(o1.ts.max(), unit="s"), "(UTC)  -> IST adds 5:30")
print("ts off 300s grid:", int((o1.ts % 300 != 0).sum()), "| ts < 2025-04-30:", int((o1.ts < 1745971200).sum()), "| ts > 2026-05-01:", int((o1.ts > 1777593600).sum()))
print("raw err value counts:\n", o1.err.value_counts(dropna=False).to_string())
print("raw state counts:", o1.state.value_counts(dropna=False).to_dict())
print("soc>100 rows:", int((o1.soc > 100).sum()), "values:", sorted(o1.loc[o1.soc > 100, "soc"].unique())[:5])
print("raw tbat describe (F):\n", o1.tbat.describe().to_string(), "\n tbat == -40 count:", int((o1.tbat == -40).sum()), "| tbat > 120F:", int((o1.tbat > 120).sum()))
print("raw ibat mean by state (old: + = charging):\n", o1.groupby("state").ibat.mean().to_string())
print("vac_in==0:", int((o1.vac_in == 0).sum()), "| 0<vac<10:", int(((o1.vac_in > 0) & (o1.vac_in < 10)).sum()))
print("soh/dv_cell/pv presence by unit:")
print(o1.groupby("f").agg(soh=("soh", lambda s: s.notna().sum()), dv=("dv_cell", lambda s: s.notna().sum()), pv=("p_pv", lambda s: s.notna().sum()), err=("err", lambda s: s.notna().sum()), n=("ts", "size")).join(dev[["system_type", "model"]]).to_string())

print("\n== battery_soh behaviour (parquet): reports once daily? unique values per unit-day sample")
s = lf.filter(pl.col("device_id") == "SV-0002").select("timestamp", "battery_soh_pct", "cycle_count").collect().to_pandas()
s["d"] = s.timestamp.dt.date
print("SV-0002 distinct soh per day (median):", s.groupby("d").battery_soh_pct.nunique().median(), "| soh first/last:", s.battery_soh_pct.iloc[0], s.battery_soh_pct.iloc[-1])
print("\n== PV signal sanity: hybrid/grid-tie pv peak vs pv_capacity_wp (parquet max pv per unit / capacity)")
pv = lf.group_by("device_id").agg(pl.col("pv_power_w").max().alias("pv_max")).collect().to_pandas().set_index("device_id").join(dev[["system_type", "pv_capacity_wp", "model"]])
pv = pv[pv.pv_capacity_wp > 0]; pv["ratio"] = (pv.pv_max / pv.pv_capacity_wp).round(2)
print(pv.sort_values("ratio").to_string())
print("\n== units with pv capacity==0 but pv reports:", int(((dev.pv_capacity_wp == 0) & dev.system_type.ne('home_ups')).sum()), " | home_ups with pv_capacity>0:", int(((dev.pv_capacity_wp > 0) & (dev.system_type == 'home_ups')).sum()))
print("hybrid settings blank:", int((dev.system_type.eq('solar_hybrid') & dev.output_priority.isna()).sum()), "| non-hybrid with settings:", int((dev.system_type.ne('solar_hybrid') & dev.output_priority.notna()).sum()))
print("area_type by area:\n", dev.groupby(["area", "area_type"]).size().to_string())
