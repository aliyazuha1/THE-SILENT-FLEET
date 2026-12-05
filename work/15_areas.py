"""STEP 6a - location-level scorecard (Part 3) -> work/area_scorecard.csv, work/area_robustness.txt.
Uses only what devices recorded. All counts are per unit so areas with more units are not favoured."""
import os, sys
import numpy as np, pandas as pd, polars as pl
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W, load_devices
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 50); pd.set_option("display.max_rows", 100)

dev = load_devices().set_index("device_id")
U = pd.read_csv(os.path.join(W, "unit_risk.csv"), index_col=0)
ev = pl.read_parquet(os.path.join(W, "events_grid_interruption.parquet")).to_pandas()
lv = pl.read_parquet(os.path.join(W, "events_low_voltage.parquet")).to_pandas()
n_units = dev.groupby("area").size()


def area_table(e: pd.DataFrame, label: str) -> pd.DataFrame:
    g = e.groupby("area")
    t = pd.DataFrame({"units": n_units, "area_type": dev.groupby("area").area_type.first()})
    t["outage_events_per_unit"] = g.size() / n_units
    t["outage_hours_per_unit"] = g.duration_min_est.sum() / 60 / n_units
    t["outage_median_min"] = g.duration_min_est.median()
    t["outage_p90_min"] = g.duration_min_est.quantile(.9)
    t["outage_max_min"] = g.duration_min_est.max()
    t["share_outages_over_60min"] = g.duration_min_est.apply(lambda s: (s > 60).mean())
    t["evening_share_6to11pm"] = g.start_hour.apply(lambda s: ((s >= 18) & (s < 23)).mean())
    t["method"] = label
    return t


T = area_table(ev[ev.confidence.isin(["HIGH", "MEDIUM"])], "HIGH+MEDIUM")
alt = {"all_candidates": ev, "HIGH_only": ev[ev.confidence == "HIGH"],
       "no_area_corroboration": ev[(ev.rows >= 2) & (ev.grid_w0_share >= 0.8)]}
rob = pd.DataFrame({k: area_table(v, k).outage_hours_per_unit for k, v in alt.items()})
rob["main_HIGH+MEDIUM"] = T.outage_hours_per_unit
with open(os.path.join(W, "area_robustness.txt"), "w", encoding="utf-8") as fh:
    fh.write("Outage hours per unit by area under 4 definitions\n" + rob.round(1).to_string() + "\n\nRanks\n" + rob.rank(ascending=False).to_string() + "\n")
print("== robustness of area ranking (outage hours/unit)\n", rob.round(1).sort_values("main_HIGH+MEDIUM", ascending=False).to_string())
print("Spearman vs main:", {c: round(rob[c].corr(rob["main_HIGH+MEDIUM"], method="spearman"), 3) for c in rob.columns if c != "main_HIGH+MEDIUM"})

T["lowv_events_per_unit"] = lv.groupby("area").size() / n_units
T["lowv_e05_share"] = lv.groupby("area").e05_share.mean()
d = pl.read_parquet(os.path.join(W, "daily_unit.parquet")).to_pandas()
dd = d[d.coverage >= 0.5].merge(dev[["area", "system_type"]], left_on="device_id", right_index=True)
T["avg_load_kwh_day"] = dd[dd.system_type != "grid_tie_solar"].groupby("area").load_kwh.mean()
Uh = U[U.system_type.isin(["solar_hybrid", "grid_tie_solar"])]
ok = Uh[Uh.pv_p995_ratio.fillna(0) >= 0.3]      # panels that are delivering at all
T["solar_units"] = Uh.groupby("area").size()
T["pv_yield_kwh_per_kwp_day"] = ok.groupby("area").pv_yield_kwh_per_kwp_day.mean()
T["solar_not_delivering_units"] = Uh[Uh.pv_p995_ratio.fillna(1) < 0.3].groupby("area").size()
T["avg_pv_cover_pct"] = ok.groupby("area").pv_cover_pct.mean()
for k, s in [("units_ups", "home_ups"), ("units_hybrid", "solar_hybrid"), ("units_gridtie", "grid_tie_solar")]:
    T[k] = dev[dev.system_type == s].groupby("area").size()
T["median_installed_va"] = dev.groupby("area").rated_va.median()
T["median_battery_kwh"] = U[U.battery_chemistry != "none"].groupby("area").nominal_kwh.median()
T["kwh_needed_median_outage"] = T.avg_load_kwh_day / 24 * T.outage_median_min / 60
T["kwh_needed_p90_outage"] = T.avg_load_kwh_day / 24 * T.outage_p90_min / 60
T["pct_units_call_this_week"] = 100 * U[U.tier == "CALL THIS WEEK"].groupby("area").size() / T.units
T = T.fillna({"units_ups": 0, "units_hybrid": 0, "units_gridtie": 0, "solar_not_delivering_units": 0,
              "solar_units": 0, "pct_units_call_this_week": 0})
T.to_csv(os.path.join(W, "area_scorecard.csv"))
cols = ["area_type", "units", "units_ups", "units_hybrid", "units_gridtie", "outage_events_per_unit", "outage_hours_per_unit", "outage_median_min",
        "outage_p90_min", "share_outages_over_60min", "evening_share_6to11pm", "lowv_events_per_unit", "avg_load_kwh_day",
        "pv_yield_kwh_per_kwp_day", "solar_not_delivering_units", "median_installed_va", "median_battery_kwh",
        "kwh_needed_median_outage", "kwh_needed_p90_outage", "pct_units_call_this_week"]
print("\n== AREA SCORECARD\n", T.sort_values("outage_hours_per_unit", ascending=False)[cols].round(2).T.to_string())
