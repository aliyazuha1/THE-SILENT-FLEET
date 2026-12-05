import os, glob, sys
import numpy as np, pandas as pd
import pyarrow.parquet as pq
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 300)
D = r"c:\Users\Aliya\OneDrive\Desktop\SILENT_FLEET_HACKATHON\silent_fleet_data"
OUT = r"c:\Users\Aliya\OneDrive\Desktop\SILENT_FLEET_HACKATHON\work"
dev = pd.read_csv(os.path.join(D, "devices.csv"))
fw = dict(zip(dev.device_id, dev.gateway_fw.astype(str)))

# ---------- parquet (metadata + schema only first)
pf = pq.ParquetFile(os.path.join(D, "all_devices.parquet"))
print("== parquet rows:", pf.metadata.num_rows, "row_groups:", pf.metadata.num_row_groups)
print(pf.schema_arrow)

NUM = ["grid_voltage_v", "grid_power_w", "pv_power_w", "load_power_w", "battery_voltage_v", "battery_current_a",
       "battery_soc_pct", "battery_soh_pct", "battery_temp_c", "cell_imbalance_mv", "cycle_count"]
EXPECTED = 365 * 288

# ---------- per-file csv profiling (one file at a time)
rows = []
cat_vals = {"status": {}, "fault": {}}
for f in sorted(glob.glob(os.path.join(D, "telemetry", "*.csv"))):
    did = os.path.splitext(os.path.basename(f))[0]
    raw = pd.read_csv(f, low_memory=False)
    old = fw[did].startswith("1.")
    df = raw.copy()
    if old:
        df = df.rename(columns={"ts": "timestamp", "unit": "device_id", "state": "battery_status", "soc": "battery_soc_pct",
                                "vbat": "battery_voltage_v", "ibat": "battery_current_a", "tbat": "battery_temp_c",
                                "vac_in": "grid_voltage_v", "p_out": "load_power_w", "p_grid": "grid_power_w",
                                "p_pv": "pv_power_w", "soh": "battery_soh_pct", "dv_cell": "cell_imbalance_mv",
                                "err": "fault_code", "cyc": "cycle_count"})
        ts_raw = pd.to_numeric(df["timestamp"], errors="coerce")
        df["ts"] = pd.to_datetime(ts_raw, unit="s", utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
        df["battery_temp_c"] = (pd.to_numeric(df["battery_temp_c"], errors="coerce") - 32) * 5 / 9
        df["battery_current_a"] = -pd.to_numeric(df["battery_current_a"], errors="coerce")
        df["device_id"] = df["device_id"].astype(str).str.replace(r"^SV(\d+)$", r"SV-\1", regex=True)
    else:
        df["ts"] = pd.to_datetime(df["timestamp"], errors="coerce")
    for c in NUM:
        if c in df: df[c] = pd.to_numeric(df[c], errors="coerce")
    r = dict(device_id=did, fw=fw[did], old=old, rows=len(df), uniq_ts=df.ts.nunique(), dup_full=raw.duplicated().sum(),
             dup_ts=df.ts.duplicated().sum(), bad_ts=df.ts.isna().sum(),
             out_of_order=int((df.ts.diff().dt.total_seconds() < 0).sum()),
             ts_min=df.ts.min(), ts_max=df.ts.max(),
             missing_vs_expected=EXPECTED - df.ts.nunique(),
             id_mismatch=int((df.device_id != did).sum()))
    s = df.drop_duplicates("ts").sort_values("ts")
    gaps = s.ts.diff().dt.total_seconds().div(60)
    r["gaps_gt5m"] = int((gaps > 5.5).sum()); r["max_gap_h"] = round(gaps.max() / 60, 2) if len(gaps) > 1 else np.nan
    r["off_grid_ts"] = int((s.ts.dt.minute % 5 != 0).sum() + (s.ts.dt.second != 0).sum())
    for c in NUM:
        if c in df:
            r[f"{c}__nulls"] = int(df[c].isna().sum()); r[f"{c}__min"] = df[c].min(); r[f"{c}__max"] = df[c].max()
    st = df["battery_status"].astype(str).str.strip() if "battery_status" in df else pd.Series(dtype=str)
    for k, v in st.value_counts(dropna=False).items(): cat_vals["status"][(old, k)] = cat_vals["status"].get((old, k), 0) + v
    fc = df["fault_code"].astype(str) if "fault_code" in df else pd.Series(dtype=str)
    for k, v in fc.value_counts(dropna=False).items(): cat_vals["fault"][(old, k)] = cat_vals["fault"].get((old, k), 0) + v
    rows.append(r)

P = pd.DataFrame(rows)
P.to_csv(os.path.join(OUT, "profile_csv_per_file.csv"), index=False)
print("\n== CSV totals: files", len(P), " rows", P.rows.sum(), " unique ts rows", P.uniq_ts.sum())
print("old (fw1) rows:", P[P.old].rows.sum(), " new (fw2) rows:", P[~P.old].rows.sum())
print("\nexpected rows per device (365d*288) =", EXPECTED)
print(P[["device_id", "fw", "rows", "uniq_ts", "dup_full", "dup_ts", "bad_ts", "out_of_order", "missing_vs_expected", "gaps_gt5m", "max_gap_h", "off_grid_ts", "id_mismatch"]].to_string())
print("\nts range overall:", P.ts_min.min(), "->", P.ts_max.max())
print("\nstatus values (old?,value):", cat_vals["status"])
print("\nfault values (old?,value):", cat_vals["fault"])
nullcols = [c for c in P.columns if c.endswith("__nulls")]
print("\nnull counts per file (non-zero):")
print(P.loc[:, ["device_id", "fw"] + nullcols].rename(columns=lambda c: c.replace("__nulls", "")).to_string())
