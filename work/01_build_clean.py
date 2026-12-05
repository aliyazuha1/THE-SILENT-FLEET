"""STEP 1 - build work/clean_telemetry.parquet from raw fw1 + fw2 CSVs (originals untouched)."""
import os, sys, json, time
import polars as pl
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import D, W, NUM, load_devices
from sf_loader import load_one


def main():
    t0 = time.time()
    dev = load_devices()
    valid = set(dev.device_id)
    old = dict(zip(dev.device_id, dev.fw_major == "1"))
    files = sorted(f[:-4] for f in os.listdir(os.path.join(D, "telemetry")) if f.endswith(".csv"))
    assert set(files) == valid, ("file/device mismatch", set(files) ^ valid)

    frames, logs, confs, xs = [], [], [], []
    for did in files:
        df, log, conf, x = load_one(did, old[did], valid)
        frames.append(df); logs.append(log)
        if conf.height: confs.append(conf)
        if x: xs.append(x)
        print(f"{did} {log['gen']} raw={log['rows_raw']} clean={log['rows_clean']} "
              f"dupx={log['exact_duplicates_removed']} conf={log['conflicting_duplicate_rows']}", flush=True)

    all_df = pl.concat(frames).sort(["device_id", "timestamp"])
    # MEASURED completeness only (no outage inference): minutes to previous / next reading of same unit
    all_df = all_df.with_columns(
        ((pl.col("timestamp") - pl.col("timestamp").shift(1)).over("device_id").dt.total_seconds() / 60).alias("gap_before_min"),
        ((pl.col("timestamp").shift(-1) - pl.col("timestamp")).over("device_id").dt.total_seconds() / 60).alias("gap_after_min"))
    all_df.write_parquet(os.path.join(W, "clean_telemetry.parquet"), compression="zstd")

    L = pd.DataFrame(logs)
    L.to_csv(os.path.join(W, "dq_per_unit.csv"), index=False)
    if confs:
        pl.concat(confs).write_csv(os.path.join(W, "dq_conflicting_duplicates.csv"))

    # cross-check: fw2 CSVs vs platform parquet (same exact-dedupe on both sides)
    pq = pl.read_parquet(os.path.join(D, "all_devices.parquet")).unique()
    pstat = (pq.group_by("device_id")
             .agg([pl.len().alias("rows_unique")] + [pl.col(c).cast(pl.Float64).sum().alias(f"sum_{c}") for c in NUM])
             .to_pandas().set_index("device_id").sort_index())
    cstat = pd.DataFrame(xs).set_index("device_id").sort_index()
    diffs = {}
    for c in ["rows_unique"] + [f"sum_{c}" for c in NUM]:
        a = cstat[c].astype(float).fillna(0)
        b = pstat.loc[cstat.index, c].astype(float).fillna(0)
        diffs[c] = int(((a - b).abs() > 1e-6 * (1 + b.abs())).sum())
    print("\nfw2 CSV vs parquet | same device set:", set(pstat.index) == set(cstat.index), "| units differing:", diffs)

    # hard assertion on conversions: SV-0001 first raw row = ts 1746037800, tbat 85.1F, ibat +0.48 (charging)
    r = all_df.filter(pl.col("device_id") == "SV-0001").head(1).to_dicts()[0]
    assert str(r["timestamp"]) == "2025-05-01 00:00:00", r["timestamp"]
    assert abs(r["battery_temp_c"] - (85.1 - 32) * 5 / 9) < 1e-6 and abs(r["battery_current_a"] + 0.48) < 1e-9, r
    assert set(all_df["device_id"].unique()) == valid

    summ = {"units": all_df["device_id"].n_unique(), "rows_clean": all_df.height, "rows_raw": int(L.rows_raw.sum()),
            "exact_duplicates_removed": int(L.exact_duplicates_removed.sum()),
            "outside_window_dropped": int(L.rows_outside_window_dropped.sum()),
            "conflicting_duplicate_rows": int(L.conflicting_duplicate_rows.sum()),
            "soc_invalid_nulled": int(L.soc_invalid_nulled.sum()),
            "temp_sentinel_nulled": int(L.temp_minus40_sentinel_nulled.sum()),
            "non_numeric_cells": int(L.non_numeric_cells.sum()), "id_mismatch": int(L.id_mismatch_vs_filename.sum()),
            "id_not_in_devices": int(L.id_not_in_devices.sum()), "ts_unparseable": int(L.ts_unparseable.sum()),
            "fw2_vs_parquet_units_differing": diffs, "ts_min": str(all_df["timestamp"].min()),
            "ts_max": str(all_df["timestamp"].max()), "seconds": round(time.time() - t0, 1)}
    json.dump(summ, open(os.path.join(W, "dq_summary.json"), "w"), indent=2)
    print(json.dumps(summ, indent=2))


if __name__ == "__main__":
    main()
