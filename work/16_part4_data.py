"""STEP 7a - data bundle for the Part 4 app -> deliverables/data/ (self-contained; originals untouched).
 params.json : measured PV yield (kWh/kWp/day), measured daytime load share, hourly load shape
 area_outage_durations.csv : HIGH+MEDIUM confidence outage events per area (start_hour, duration)
 area_scorecard.csv, households.csv (fleet units), catalogue.csv (copy)"""
import os, sys, json, shutil
import numpy as np, pandas as pd, polars as pl
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W, D, OUT, load_devices

os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
DD = os.path.join(OUT, "data")
dev = load_devices().set_index("device_id")
U = pd.read_csv(os.path.join(W, "unit_risk.csv"), index_col=0)
hr = pl.read_parquet(os.path.join(W, "hourly_unit.parquet")).to_pandas()

# measured PV yield: grid-tie units are the clean potential-yield reference (no battery curtailment)
gt = U[(U.system_type == "grid_tie_solar")]
yield_fleet = float(gt.pv_yield_kwh_per_kwp_day.median())
yield_area = gt.groupby("area").pv_yield_kwh_per_kwp_day.mean().round(2).to_dict()
hyb_ok = U[(U.system_type == "solar_hybrid") & (U.pv_p995_ratio >= 0.3)]
# measured daytime (9-16h) share of load on the circuits the units serve
h = hr[hr.device_id.isin(U[U.system_type != "grid_tie_solar"].index)]
prof = h.groupby("hour").load_w.mean()
day_share = float(prof.loc[9:15].sum() / prof.sum())
shape = (prof / prof.sum()).round(5).to_dict()
pvprof = hr[hr.device_id.isin(gt.index)].groupby("hour").pv_w.mean()
params = {"pv_yield_kwh_per_kwp_day_fleet": round(yield_fleet, 2), "pv_yield_by_area_gridtie": yield_area,
          "pv_yield_note": "median of 4 grid-tie units over 12 months (no battery curtailment); hybrids with delivering panels average "
                           f"{hyb_ok.pv_yield_kwh_per_kwp_day.mean():.2f} because their battery fills and surplus has nowhere to go",
          "daytime_load_share_9_16": round(day_share, 3), "load_shape_by_hour": {int(k): v for k, v in shape.items()},
          "pv_shape_by_hour": {int(k): round(float(v / pvprof.sum()), 5) for k, v in pvprof.items()},
          "hybrid_grid_export_kwh_day_median": float(U[U.system_type == "solar_hybrid"].grid_export_kwh_day.median())}
json.dump(params, open(os.path.join(DD, "params.json"), "w"), indent=2)

ev = pl.read_parquet(os.path.join(W, "events_grid_interruption.parquet")).to_pandas()
ev = ev[ev.confidence.isin(["HIGH", "MEDIUM"])][["area", "device_id", "start", "start_hour", "duration_min_est", "confidence"]]
ev.to_csv(os.path.join(DD, "area_outage_durations.csv"), index=False)
shutil.copy(os.path.join(W, "area_scorecard.csv"), os.path.join(DD, "area_scorecard.csv"))
shutil.copy(os.path.join(D, "catalogue.csv"), os.path.join(DD, "catalogue.csv"))
cols = ["system_type", "model", "area", "area_type", "rated_w", "rated_va", "system_voltage_v", "battery_chemistry", "battery_capacity_ah",
        "nominal_kwh", "pv_capacity_wp", "battery_age_months", "load_kwh_day", "load_max_w", "load_peak_ratio", "pv_kwh_day", "pv_p995_ratio",
        "grid_import_kwh_day", "outage_hours", "score", "tier", "drivers"]
U[cols].round(2).to_csv(os.path.join(DD, "households.csv"))
print(json.dumps({k: v for k, v in params.items() if k not in ("load_shape_by_hour", "pv_shape_by_hour")}, indent=1))
print("hourly load share (0-23):", {k: round(v, 3) for k, v in params["load_shape_by_hour"].items()})
print(os.listdir(DD))
