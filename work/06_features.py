"""STEP 3b - one row per unit of explainable metrics -> work/unit_features.csv (uses daily/hourly/events aggregates only)."""
import os, sys
import numpy as np, pandas as pd, polars as pl
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W, load_devices
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 80); pd.set_option("display.max_rows", 100)

dev = load_devices().set_index("device_id")
d = pl.read_parquet(os.path.join(W, "daily_unit.parquet")).to_pandas()
d["date"] = pd.to_datetime(d["date"]); d["month"] = d.date.dt.to_period("M")
good = d[d.coverage >= 0.5]
ev = pl.read_parquet(os.path.join(W, "events_grid_interruption.parquet")).to_pandas()
evk = ev[ev.confidence.isin(["HIGH", "MEDIUM"])]
lv = pl.read_parquet(os.path.join(W, "events_low_voltage.parquet")).to_pandas()

F = dev[["system_type", "model", "area", "area_type", "rated_w", "rated_va", "system_voltage_v", "battery_capacity_ah", "battery_chemistry",
         "pv_capacity_wp", "output_priority", "charger_priority", "install_date", "battery_install_date", "gateway_fw", "app_connected"]].copy()
F["nominal_kwh"] = (F.system_voltage_v * F.battery_capacity_ah / 1000)
F["battery_age_months"] = ((pd.Timestamp("2026-04-30") - pd.to_datetime(F.battery_install_date)).dt.days / 30.4).round(1)

g = good.groupby("device_id")
F["load_kwh_day"] = g.load_kwh.mean(); F["load_max_w"] = g.load_max_w.max()
F["load_peak_ratio"] = F.load_max_w / F.rated_w
F["pv_kwh_day"] = g.pv_kwh.mean(); F["grid_import_kwh_day"] = g.grid_import_kwh.mean(); F["grid_export_kwh_day"] = g.grid_export_kwh.mean()
F["pv_yield_kwh_per_kwp_day"] = F.pv_kwh_day / (F.pv_capacity_wp / 1000).replace(0, np.nan)
F["pv_cover_pct"] = 100 * F.pv_kwh_day / F.load_kwh_day.replace(0, np.nan)
F["e01_rows"] = g.e01_rows.sum(); F["e01_days"] = g.e01_rows.apply(lambda s: (s > 0).sum())
F["e03_rows"] = g.e03_rows.sum(); F["e04_rows"] = g.e04_rows.sum(); F["e05_rows"] = g.e05_rows.sum(); F["unk_rows"] = g.unk_rows.sum()
F["soc_min_mean"] = g.soc_min.mean(); F["dod_mean"] = (good.soc_max - good.soc_min).groupby(good.device_id).mean()
F["days_soc_below20_pct"] = 100 * g.soc_min.apply(lambda s: (s < 20).mean())
F["days_soc_below10_pct"] = 100 * g.soc_min.apply(lambda s: (s < 10).mean())
F["temp_mean"] = g.temp_mean.mean(); F["temp_max"] = g.temp_max.max()
F["days_temp_over35_pct"] = 100 * g.temp_max.apply(lambda s: (s > 35).mean()); F["days_temp_over40_pct"] = 100 * g.temp_max.apply(lambda s: (s > 40).mean())
F["imb_mean"] = g.imb_mean.mean(); F["imb_max"] = g.imb_max.max()

def slope_per_month(s):  # linear slope of a daily series, per 30 days
    s = s.dropna()
    if len(s) < 60: return np.nan
    x = (s.index - s.index.min()).days.values if hasattr(s.index, "days") else np.arange(len(s))
    return np.polyfit(np.arange(len(s)), s.values, 1)[0] * 30

for col, name in [("soh", "soh_slope_pm"), ("imb_mean", "imb_slope_pm"), ("temp_mean", "temp_slope_pm"), ("cycles", "cycles_pm")]:
    F[name] = good.set_index("date").groupby("device_id")[col].apply(slope_per_month)
F["soh_first"] = good.groupby("device_id").soh.first(); F["soh_last"] = good.groupby("device_id").soh.last()
F["cycles_first"] = g.cycles.first(); F["cycles_last"] = g.cycles.last()

# outage exposure (HIGH+MEDIUM only; LOW kept separately)
e = evk.groupby("device_id")
F["outage_events"] = e.size(); F["outage_hours"] = e.duration_min_est.sum() / 60
F["outage_median_min"] = e.duration_min_est.median(); F["outage_p90_min"] = e.duration_min_est.quantile(.9); F["outage_max_min"] = e.duration_min_est.max()
F["outage_events_high"] = ev[ev.confidence == "HIGH"].groupby("device_id").size()
F["outage_events_low_conf"] = ev[ev.confidence == "LOW"].groupby("device_id").size()
F["lowv_events"] = lv.groupby("device_id").size(); F["e05_event_share"] = lv.groupby("device_id").e05_share.mean()
F["outage_soc_min_mean"] = evk.groupby("device_id").soc_min.mean()
F["outage_ended_empty_pct"] = 100 * evk.groupby("device_id").soc_min.apply(lambda s: (s <= 10).mean())
F["outage_e03_pct"] = 100 * evk.groupby("device_id").e03_share.apply(lambda s: (s > 0).mean())
F["outage_load_w_mean"] = e.load_mean_w.mean()
F["outage_kwh_needed_p90"] = (evk.assign(k=evk.load_mean_w * evk.duration_min_est / 60000).groupby("device_id").k.quantile(.9))
# solar behaviour (hybrids/grid-tie)
F["first_full_hour_med"] = good.groupby("device_id").first_full_hour.median()
F["days_full_before11_pct"] = 100 * g.first_full_hour.apply(lambda s: (s.dropna() < 11).sum() / max(len(s), 1))
F["full_day_import_pct"] = 100 * g.full_day_import_rows.sum() / g.full_day_rows.sum().replace(0, np.nan)
F["grid_chg_hours_day"] = g.grid_chg_rows.mean() / 12
F["data_coverage"] = d.groupby("device_id").coverage.mean()
F.to_csv(os.path.join(W, "unit_features.csv"))
print(F.shape)
cols_ups = ["model", "area", "battery_age_months", "load_kwh_day", "load_peak_ratio", "e01_rows", "e03_rows", "dod_mean", "days_soc_below20_pct",
            "temp_mean", "days_temp_over35_pct", "outage_events", "outage_hours", "outage_median_min", "outage_p90_min", "outage_ended_empty_pct", "cycles_pm"]
print(F[F.system_type == "home_ups"][cols_ups].round(2).to_string())
