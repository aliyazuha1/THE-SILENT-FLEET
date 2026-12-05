"""Evidence tests for outage / low-voltage rules (read-only on clean data)."""
import os, sys
import numpy as np, polars as pl, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W, load_devices
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 200)

dev = load_devices().set_index("device_id")
lf = pl.scan_parquet(os.path.join(W, "clean_telemetry.parquet"))
v = pl.col("grid_voltage_v")

print("== 1. representation of low voltage per unit: share of low rows that are exactly 0 V")
r = (lf.filter(v < 100).group_by("device_id").agg(pl.len().alias("low_rows"), (v == 0).sum().alias("zero_rows"))
     .collect().to_pandas().set_index("device_id").join(dev[["system_type", "model", "gateway_fw", "area", "app_connected", "install_date"]]))
r["zero_share"] = (r.zero_rows / r.low_rows).round(3)
r["form"] = np.where(r.zero_share > 0.9, "ZERO-V", np.where(r.zero_share < 0.1, "LOW-V(0-100)", "mixed"))
print(r.form.value_counts().to_string())
for c in ["gateway_fw", "system_type", "area", "app_connected"]:
    print(f"\nform x {c}\n", pd.crosstab(r[c], r.form).to_string())
print("\nunits by form:\n", r.sort_values(["area", "form"])[["area", "form", "low_rows", "zero_share", "model", "gateway_fw"]].to_string())

print("\n== 2. cross-unit concurrency within an area (evidence of a REAL grid event vs unit-level artefact)")
low = (lf.select("device_id", "timestamp", (v < 100).alias("low")).collect().to_pandas()
       .merge(dev[["area"]], left_on="device_id", right_index=True))
g = low.groupby(["area", "timestamp"]).agg(n=("low", "size"), k=("low", "sum")).reset_index()
g = g[g.n >= 3]
g["frac"] = g.k / g.n
ev = g[g.k > 0]
print("area-timestamps with >=1 unit low:", len(ev), "| of which ALL units (n>=3) low:", int((ev.frac == 1).sum()),
      "| majority (>=50%):", int((ev.frac >= .5).sum()), "| single unit only:", int((ev.k == 1).sum()))
# expected concurrency if outages were independent per unit
p = low.groupby("device_id").low.mean()
print("mean low-rate per unit: %.4f" % p.mean())
byarea = ev.groupby("area").apply(lambda d: pd.Series({"events_ts": len(d), "pct_all_units_low": round((d.frac == 1).mean(), 3),
                                                        "pct_single_unit": round((d.k == 1).mean(), 3)}), include_groups=False)
print(byarea.to_string())

print("\n== 3. is missing telemetry related to low voltage?  (reading after a >5.5 min gap vs before)")
d = (lf.sort(["device_id", "timestamp"]).with_columns(
    v.shift(1).over("device_id").alias("v_prev"), pl.col("gap_before_min").alias("gap"))
    .filter(pl.col("gap") > 5.5).select("device_id", "gap", "v_prev", v.alias("v_now")).collect().to_pandas())
print("rows following a gap:", len(d))
print("voltage BEFORE gap < 100 V: %.3f | voltage AFTER gap < 100 V: %.3f | both normal (>=200): %.3f" % (
    (d.v_prev < 100).mean(), (d.v_now < 100).mean(), ((d.v_prev >= 200) & (d.v_now >= 200)).mean()))
base = lf.select((v < 100).mean()).collect().item()
print("baseline share of all rows with v<100: %.4f" % base)
d["bucket"] = pd.cut(d.gap, [5.5, 10.5, 15.5, 30, 60, 600, 1e9], labels=["<=10", "<=15", "<=30", "<=60", "<=10h", ">10h"])
print(d.groupby("bucket", observed=True).apply(lambda x: pd.Series({"n": len(x), "pct_normal_both_sides": round(((x.v_prev >= 200) & (x.v_now >= 200)).mean(), 3),
                                                                     "pct_low_either_side": round(((x.v_prev < 100) | (x.v_now < 100)).mean(), 3)}), include_groups=False).to_string())

print("\n== 4. where does E05 switch on?  (units that report faults)")
ev5 = lf.filter(pl.col("fault_code").is_not_null() & (v >= 100) & (v < 260)).with_columns(((v // 5) * 5).alias("vbin")).group_by("vbin").agg(
    pl.len().alias("n"), (pl.col("fault_code") == "E05").mean().alias("p_E05")).sort("vbin").collect().to_pandas()
print(ev5[ev5.vbin <= 225].round(3).to_string())
print("E05 rows where v>=200:", lf.filter((pl.col("fault_code") == "E05") & (v >= 200)).select(pl.len()).collect().item(),
      "| E05 rows where v<200:", lf.filter((pl.col("fault_code") == "E05") & (v < 200)).select(pl.len()).collect().item())

print("\n== 5. zero-volt rows with grid_power_w > 0 (grid still flowing?)")
z = lf.filter((v == 0) & (pl.col("grid_power_w") != 0)).select("device_id", "timestamp", "grid_power_w", "battery_status", "load_power_w").collect().to_pandas()
print(len(z)); print(z.head(8).to_string()); print(z.device_id.value_counts().head(5).to_string())

print("\n== 6. voltage 180-200 V and 100-150 V presence (to see natural cut points) - 2V histogram 140..215")
h = lf.filter((v >= 140) & (v < 215)).with_columns(((v // 5) * 5).alias("b")).group_by("b").len().sort("b").collect().to_pandas()
print(h.to_string())
