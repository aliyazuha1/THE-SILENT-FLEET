import os, glob, sys
import numpy as np, pandas as pd
import pyarrow.parquet as pq
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 300)
D = r"c:\Users\Aliya\OneDrive\Desktop\SILENT_FLEET_HACKATHON\silent_fleet_data"
W = r"c:\Users\Aliya\OneDrive\Desktop\SILENT_FLEET_HACKATHON\work"
dev = pd.read_csv(os.path.join(D, "devices.csv")).set_index("device_id")
P = pd.read_csv(os.path.join(W, "profile_csv_per_file.csv"))

# 1. global min/max per column, split old vs new gateway (converted units for old)
NUM = ["grid_voltage_v", "grid_power_w", "pv_power_w", "load_power_w", "battery_voltage_v", "battery_current_a",
       "battery_soc_pct", "battery_soh_pct", "battery_temp_c", "cell_imbalance_mv", "cycle_count"]
print("== global min / max per column, by gateway generation (old units converted to new convention)")
for old in (False, True):
    sub = P[P.old == old]
    print("OLD fw1" if old else "NEW fw2")
    print(pd.DataFrame({c: [sub[f"{c}__min"].min(), sub[f"{c}__max"].max(), int(sub[f"{c}__nulls"].sum()), int(sub.rows.sum())] for c in NUM},
                       index=["min", "max", "nulls", "rows"]).T.to_string())

# 2. which files lack which sensors (all-null columns) -> 'does not measure'
print("\n== all-null columns per file (unit does not report that quantity)")
allnull = {}
for _, r in P.iterrows():
    cols = tuple(c for c in NUM if f"{c}__nulls" in P and r[f"{c}__nulls"] == r.rows)
    allnull.setdefault(cols, []).append(r.device_id)
for cols, ids in allnull.items():
    print(f"{len(ids):2d} units lack {list(cols)}\n    e.g. {ids[:6]}  types: {dev.loc[ids, 'system_type'].value_counts().to_dict()}  chem: {dev.loc[ids, 'battery_chemistry'].value_counts().to_dict()}")

# 3. partial null (sensor dropouts)
print("\n== partial nulls (0 < nulls < rows) in new-format files")
pn = []
for _, r in P.iterrows():
    for c in NUM:
        n = r.get(f"{c}__nulls", 0)
        if 0 < n < r.rows: pn.append((r.device_id, c, int(n), round(100 * n / r.rows, 2)))
print(pd.DataFrame(pn, columns=["device", "col", "nulls", "pct"]).groupby("col").agg(units=("device", "nunique"), tot=("nulls", "sum"), max_pct=("pct", "max")).to_string())

# 4. parquet: per-column stats without loading all (column-wise)
pqf = os.path.join(D, "all_devices.parquet")
print("\n== parquet column-wise checks")
ids = pq.read_table(pqf, columns=["device_id"]).to_pandas().device_id
print("devices in parquet:", ids.nunique(), "| rows", len(ids))
print("fw1 devices in parquet:", sorted(set(ids) & set(dev.index[dev.gateway_fw.astype(str).str.startswith('1.')])))
t = pq.read_table(pqf, columns=["device_id", "timestamp"]).to_pandas()
print("ts range:", t.timestamp.min(), t.timestamp.max(), "| dup(device,ts):", t.duplicated().sum(), "| ts < 2025-05-01:", (t.timestamp < "2025-05-01").sum(), "| ts > 2026-04-30 23:59:",(t.timestamp >= "2026-05-01").sum())
print("minute%5!=0:", int((t.timestamp.dt.minute % 5 != 0).sum()), " sec!=0:", int((t.timestamp.dt.second != 0).sum()))
print("is parquet time-sorted per device:", bool(t.groupby("device_id").timestamp.apply(lambda s: s.is_monotonic_increasing).all()))
print("odd timestamps sample:\n", t[(t.timestamp < "2025-05-01") | (t.timestamp >= "2026-05-01")].head(10).to_string())
