"""STEP 2 (runner) - builds events_grid_interruption.parquet and events_low_voltage.parquet. See 04_events.py for rules."""
import os, sys, importlib.util
import polars as pl
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W, load_devices
_spec = importlib.util.spec_from_file_location("ev04", os.path.join(os.path.dirname(__file__), "04_events.py"))
ev04 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(ev04)


def main():
    dev = load_devices()
    devpl = pl.from_pandas(dev[["device_id", "area", "system_type"]])
    df = pl.read_parquet(os.path.join(W, "clean_telemetry.parquet")).join(devpl, on="device_id")
    v = pl.col("grid_voltage_v")
    df = df.with_columns((v < 100).alias("cand"), ((v >= 100) & (v < 200)).alias("lowv"))
    conc = df.group_by(["area", "timestamp"]).agg(
        pl.len().alias("n_area"), pl.col("cand").cast(pl.Int64).sum().alias("k_cand"),
        pl.col("lowv").cast(pl.Int64).sum().alias("k_lowv"))
    df = df.join(conc, on=["area", "timestamp"], how="left")
    one = pl.col("n_area") > 1
    df = df.with_columns(
        pl.when(one).then((pl.col("k_cand") - pl.col("cand").cast(pl.Int64)) / (pl.col("n_area") - 1)).otherwise(None).alias("nb_cand"),
        pl.when(one).then((pl.col("k_lowv") - pl.col("lowv").cast(pl.Int64)) / (pl.col("n_area") - 1)).otherwise(None).alias("nb_lowv"))

    g = ev04.make_events(df, "cand", "nb_cand")
    corr = pl.col("area_corroboration").fill_null(0) >= 0.5
    w0 = pl.col("grid_w0_share") >= 0.8
    long_ = pl.col("rows") >= 2
    g = g.with_columns(pl.when(long_ & w0 & corr).then(pl.lit("HIGH"))
                       .when((long_ & w0) | corr).then(pl.lit("MEDIUM")).otherwise(pl.lit("LOW")).alias("confidence"))
    g = g.join(devpl, on="device_id")
    g.write_parquet(os.path.join(W, "events_grid_interruption.parquet"))

    lv = ev04.make_events(df, "lowv", "nb_lowv")
    lv = lv.with_columns(pl.when((pl.col("e05_share") >= 0.5) | (pl.col("area_corroboration").fill_null(0) >= 0.5))
                         .then(pl.lit("MEDIUM")).otherwise(pl.lit("LOW")).alias("confidence"))
    lv = lv.join(devpl, on="device_id")
    lv.write_parquet(os.path.join(W, "events_low_voltage.parquet"))

    print("GRID INTERRUPTION events:", g.height, "| rows:", int(g["rows"].sum()))
    print(g.group_by("confidence").agg(pl.len().alias("events"), pl.col("rows").sum().alias("rows"),
                                       pl.col("duration_min_est").median().alias("median_min"),
                                       pl.col("boundary_uncertain").mean().alias("boundary_unc")).sort("confidence"))
    print("LOW-VOLTAGE events:", lv.height, "| rows:", int(lv["rows"].sum()))
    print(lv.group_by("confidence").agg(pl.len().alias("events"), pl.col("rows").sum().alias("rows"),
                                        pl.col("rows").median().alias("median_rows")).sort("confidence"))
    print("rows 150-180 V:", df.filter((v >= 150) & (v < 180)).height, "| rows 100-200 V:", int(df["lowv"].sum()))
    d = g.filter(pl.col("confidence").is_in(["HIGH", "MEDIUM"]))
    print(d.group_by("area").agg(pl.len().alias("events"), (pl.col("duration_min_est").sum() / 60).round(1).alias("hours"))
          .sort("hours", descending=True))


if __name__ == "__main__":
    main()
