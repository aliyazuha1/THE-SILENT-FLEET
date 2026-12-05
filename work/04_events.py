"""STEP 2 - Grid interruption + low-voltage EVENT tables with explicit confidence tiers.

Rules (documented in deliverables/assumptions.md):
 * CANDIDATE grid interruption row : grid_voltage_v < 100 V  (0 V and the 0-100 V residual-reading form).
   grid_power_w == 0 is NOT used alone (also true in 3.7% of normal-voltage rows, e.g. hybrid on solar).
 * Event = run of consecutive candidate rows with no telemetry gap inside (gap_before <= 5.5 min).
 * Missing telemetry is never an outage. Gaps only mark events as boundary-uncertain.
 * Confidence:
     HIGH   : >=2 readings (>=10 min) AND grid power ~0 in >=80% rows AND >=50% of the other units in the same area
              were also low at the same timestamps (independent corroboration)
     MEDIUM : (>=2 readings AND grid power ~0) OR area corroboration >=50%
     LOW    : everything else (single isolated reading / grid power still flowing / no corroboration)
 * LOW-VOLTAGE event: 100 <= V < 200 (data has nothing in 100-150 or 186-204 V). Device-flag evidence = E05 share.
"""
import os, sys
import polars as pl
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W, load_devices


def make_events(df: pl.DataFrame, flag: str, nb: str) -> pl.DataFrame:
    f = pl.col(flag)
    cont = (pl.col("gap_before_min") <= 5.5).fill_null(False)
    d = df.sort(["device_id", "timestamp"]).with_columns(
        (f & ~(f.shift(1).over("device_id").fill_null(False) & cont)).cast(pl.Int8).alias("new"))
    d = d.with_columns(pl.col("new").cum_sum().over("device_id").alias("run"))
    v = pl.col("grid_voltage_v")
    ev = d.filter(f).group_by(["device_id", "run"], maintain_order=True).agg(
        pl.col("timestamp").min().alias("start"), pl.col("timestamp").max().alias("end"), pl.len().alias("rows"),
        v.min().alias("v_min"), v.max().alias("v_max"),
        (pl.col("grid_power_w").abs() <= 5).mean().alias("grid_w0_share"),
        (v == 0).mean().alias("zero_v_share"),
        (pl.col("battery_status") == "discharging").mean().alias("dsg_share"),
        (pl.col("fault_code") == "E03").mean().alias("e03_share"),
        (pl.col("fault_code") == "E05").mean().alias("e05_share"),
        pl.col("load_power_w").mean().alias("load_mean_w"), pl.col("pv_power_w").mean().alias("pv_mean_w"),
        pl.col("battery_soc_pct").first().alias("soc_start"), pl.col("battery_soc_pct").min().alias("soc_min"),
        pl.col("battery_soc_pct").last().alias("soc_end"),
        pl.col(nb).mean().alias("area_corroboration"), pl.col("n_area").mean().alias("n_area_units"),
        pl.col("gap_before_min").first().alias("gap_before"), pl.col("gap_after_min").last().alias("gap_after"))
    ev = ev.with_columns(
        ((pl.col("gap_before").fill_null(99) > 5.5) | (pl.col("gap_after").fill_null(99) > 5.5)).alias("boundary_uncertain"),
        (pl.col("rows") * 5).alias("duration_min_est"),
        ((pl.col("rows") - 1) * 5).alias("duration_min_lower"),
        pl.col("start").dt.hour().alias("start_hour"))
    return ev
