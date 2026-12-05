"""Per-unit loader: standardises one raw telemetry CSV (fw1 or fw2) into the clean fw2 convention.

CLEAN conventions:
  timestamp IST (naive) | battery_current_a + = discharging, - = charging | battery_temp_c in C
  battery_status charging/discharging/idle | fault_code E00..E06, UNK (undocumented numeric code; raw in fault_raw),
  null = unit does not report faults.
Gaps are only MEASURED elsewhere; nothing here infers outages.
"""
import os
import polars as pl
from sf_config import D, START, END, NUM, OLD_MAP, STATE_MAP, CANON


def load_one(did: str, old: bool, valid_ids: set):
    log = {"device_id": did, "gen": "fw1" if old else "fw2"}
    raw = pl.read_csv(os.path.join(D, "telemetry", f"{did}.csv"), infer_schema_length=0)  # all text first
    log["rows_raw"] = raw.height
    if old:
        raw = raw.rename(OLD_MAP)

    # numeric parsing: unparseable text -> null (counted)
    garbage = 0
    for c in NUM:
        if c in raw.columns:
            before = raw[c].null_count()
            raw = raw.with_columns(pl.col(c).cast(pl.Float64, strict=False))
            garbage += raw[c].null_count() - before
    log["non_numeric_cells"] = garbage

    # device id validation (fw1 has no hyphen: SV0020 -> SV-0020)
    ids = raw["device_id"].str.strip_chars()
    if old:
        ids = ids.str.replace(r"^SV(\d+)$", "SV-${1}")
    log["id_mismatch_vs_filename"] = int((ids != did).sum())
    log["id_not_in_devices"] = int((~ids.is_in(list(valid_ids))).sum())

    # timestamp -> IST
    if old:
        ts_int = raw["timestamp"].cast(pl.Int64, strict=False)   # epoch seconds, UTC
        log["ts_unparseable"] = int(ts_int.is_null().sum())
        ts = pl.from_epoch(ts_int, time_unit="s").dt.cast_time_unit("us") + pl.duration(hours=5, minutes=30)
        raw = raw.with_columns(ts.alias("timestamp"))
    else:
        raw = raw.with_columns(pl.col("timestamp").str.to_datetime(strict=False))
        log["ts_unparseable"] = int(raw["timestamp"].is_null().sum())

    # status / fault raw handling
    if old:
        fr = raw["fault_code"].cast(pl.Float64, strict=False)
        raw = raw.with_columns(pl.Series("fault_raw", [None if v is None else str(int(v)) for v in fr.to_list()],
                                         dtype=pl.Utf8))
        raw = raw.with_columns(pl.col("battery_status").replace(STATE_MAP).alias("battery_status"))
    else:
        raw = raw.with_columns(pl.col("fault_code").alias("fault_raw"))
    raw = raw.with_columns(pl.lit(did).alias("device_id")).drop_nulls("timestamp")

    for c in CANON:
        if c not in raw.columns:
            raw = raw.with_columns(pl.lit(None).alias(c))
    df = raw.select(CANON).with_columns([pl.col(c).cast(pl.Float64) for c in NUM])

    # exact duplicates
    df = df.unique(maintain_order=True)
    log["rows_after_exact_dedupe"] = df.height
    log["exact_duplicates_removed"] = log["rows_raw"] - log["ts_unparseable"] - df.height
    xstats = None
    if not old:  # fingerprint for fw2 CSV vs platform parquet cross-check
        xstats = {"device_id": did, "rows_unique": df.height, **{f"sum_{c}": df[c].sum() for c in NUM}}

    # outside the stated export window (e.g. 2000-01-01 clock reset)
    inwin = (pl.col("timestamp") >= START) & (pl.col("timestamp") < END)
    log["rows_outside_window_dropped"] = int(df.select((~inwin).sum()).item())
    df = df.filter(inwin)

    # same timestamp, different values -> keep last, record
    conf = df.filter(pl.struct(["device_id", "timestamp"]).is_duplicated())
    log["conflicting_duplicate_rows"] = conf.height
    df = df.unique(subset=["device_id", "timestamp"], keep="last", maintain_order=True)

    # invalid readings -> null (counted). SOC>100 (255 sentinel) and temp == -40 (sentinel, in C or F)
    soc_bad = (pl.col("battery_soc_pct") > 100) | (pl.col("battery_soc_pct") < 0)
    log["soc_invalid_nulled"] = int(df.select(soc_bad.sum()).item())
    log["temp_minus40_sentinel_nulled"] = int(df.select((pl.col("battery_temp_c") == -40).sum()).item())
    df = df.with_columns(
        pl.when(soc_bad).then(None).otherwise(pl.col("battery_soc_pct")).alias("battery_soc_pct"),
        pl.when(pl.col("battery_temp_c") == -40).then(None).otherwise(pl.col("battery_temp_c")).alias("battery_temp_c"))

    # unit / sign / code standardisation for fw1
    if old:
        df = df.with_columns(((pl.col("battery_temp_c") - 32) * 5 / 9).alias("battery_temp_c"),
                             (-pl.col("battery_current_a")).alias("battery_current_a"))
        f = pl.col("fault_raw").cast(pl.Float64, strict=False)
        df = df.with_columns(
            pl.when(f.is_null()).then(None)
            .when(f.is_between(0, 6)).then(pl.concat_str([pl.lit("E0"), f.cast(pl.Int64).cast(pl.Utf8)]))
            .otherwise(pl.lit("UNK")).alias("fault_code"))
    df = df.with_columns(pl.lit("fw1" if old else "fw2").alias("gen"))
    log["rows_clean"] = df.height
    return df, log, conf, xstats
