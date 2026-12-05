"""Explainable risk rules. Every point traces to a measured number; each driver carries a plain-language evidence string.
Tiers: >=50 CALL THIS WEEK | 25-49 CALL THIS MONTH | 10-24 MONITOR | <10 HEALTHY.
Thresholds are assumptions (documented in deliverables/assumptions.md)."""
import pandas as pd


def _f(r, k, d=0.0):
    v = r.get(k)
    return d if v is None or pd.isna(v) else v


def hybrid_drivers(r):
    out = []
    m, soh, sl = _f(r, "months_to_80_soh", 999), _f(r, "soh_last"), _f(r, "soh_slope_pm_clean")
    p = 40 if m <= 12 else 30 if m <= 18 else 15 if m <= 30 else 0
    imb = _f(r, "imb_last30")
    p += 25 if imb >= 70 else 15 if imb >= 55 else 0
    if _f(r, "imb_slope_recent_pm") >= 3 and imb >= 50:
        p += 10
    replaced = pd.notna(r.get("replaced_on"))
    if replaced and _f(r, "dod_after_repl") >= 65:
        p += 25
    if p:
        e = (f"SOH {soh:.1f}% falling {abs(sl):.2f} pts/month (~{m:.0f} months to 80%); cell imbalance {imb:.0f} mV "
             f"(prev 60d {_f(r, 'imb_prev60'):.0f}); daily SOC swing ~{_f(r, 'dod_mean'):.0f}% on a {_f(r, 'nominal_kwh'):.1f} kWh pack "
             f"serving {_f(r, 'load_kwh_day'):.1f} kWh/day")
        if replaced:
            e += f"; battery already replaced {r['replaced_on']} yet daily swing is still {_f(r, 'dod_after_repl'):.0f}% -> same wear will repeat"
        out.append((p, "BATTERY_WEAR", e))
    if _f(r, "pv_p995_ratio", 1) < 0.2 and r["pv_capacity_wp"] > 0:
        out.append((45, "SOLAR_NOT_DELIVERING",
                    f"{r['pv_capacity_wp']:.0f} Wp installed but peak PV output only {_f(r, 'pv_p995_w'):.0f} W and {_f(r, 'pv_kwh_day'):.2f} kWh/day all year; "
                    f"battery sits at ~100% and {_f(r, 'grid_import_kwh_day'):.1f} kWh/day still comes from the grid"))
    e03 = _f(r, "e03_outage_events")
    p = 35 if e03 >= 50 else 25 if e03 >= 15 else 10 if e03 >= 5 else 0
    if p:
        out.append((p, "SHUTS_OFF_IN_OUTAGE",
                    f"{e03:.0f} grid interruptions ended in low-battery shutdown (E03); battery only ~{_f(r, 'outage_soc_start_mean'):.0f}% full when outages began, "
                    f"{100 * _f(r, 'outage_evening_share'):.0f}% of outages start 6-11pm"))
    if _f(r, "days_full_before11_pct") >= 50 and _f(r, "pv_capacity_wp") >= 2000:
        out.append((10, "SOLAR_WASTED", f"battery full before 11am on {_f(r, 'days_full_before11_pct'):.0f}% of days with "
                    f"{r['pv_capacity_wp']:.0f} Wp on a {_f(r, 'nominal_kwh'):.1f} kWh battery - midday surplus has nowhere to go"))
    if pd.isna(r.get("output_priority")):
        extra = f"; unit grid-charges ~{_f(r, 'grid_chg_hours_day'):.1f} h/day" if _f(r, "grid_chg_hours_day") > 0.5 else ""
        out.append((5, "SETTINGS_UNKNOWN", "installer never recorded output/charger priority" + extra))
    elif r.get("charger_priority") == "solar_and_utility" and _f(r, "grid_chg_hours_day") > 0.5:
        out.append((3, "GRID_CHARGING", f"charger set to solar+utility and it grid-charges ~{_f(r, 'grid_chg_hours_day'):.1f} h/day"))
    return out


def ups_drivers(r):
    out = []
    age = _f(r, "battery_age_months")
    p = 25 if age >= 36 else 12 if age >= 30 else 0
    if p:
        out.append((p, "OLD_LEAD_ACID", f"lead-acid battery {age:.0f} months old (typical life 3-5 yrs, assumption); "
                    "unit has no SOH/imbalance sensor so wear is invisible"))
    if _f(r, "cycles_pm") >= 3:
        out.append((10, "HEAVY_CYCLING", f"{_f(r, 'cycles_pm'):.1f} battery cycles/month (fleet UPS median ~1)"))
    return out


def common_drivers(r):
    out = []
    ovd = _f(r, "ov_days_pct")
    p = 30 if ovd >= 30 else 20 if ovd >= 15 else 10 if ovd >= 5 else 0
    if p:
        sil = "" if _f(r, "reports_faults") > 0 else " (this model never logs overload faults, so it is silent)"
        out.append((p, "OVERLOAD", f"load exceeded the {r['rated_w']:.0f} W rating on {ovd:.0f}% of days (p99 {_f(r, 'p99_load_w'):.0f} W, "
                    f"mostly around {_f(r, 'ov_peak_hour'):.0f}:00); E01 trips: {_f(r, 'e01_rows'):.0f}{sil}"))
    t35 = _f(r, "days_temp_over35_pct")
    p = 15 if t35 >= 20 else 10 if t35 >= 12 else 0
    if p:
        out.append((p + (5 if _f(r, "temp_max") >= 40 else 0), "RUNS_HOT", f"battery above 35C on {t35:.0f}% of days (max {_f(r, 'temp_max'):.1f}C)"))
    oh = _f(r, "outage_hours")
    if oh >= 150:
        out.append((10, "HIGH_OUTAGE_AREA", f"{oh:.0f} h of high-confidence grid interruptions in 12 months "
                    f"({_f(r, 'outage_events'):.0f} events, median {_f(r, 'outage_median_min'):.0f} min)"))
    elif oh >= 80:
        out.append((5, "HIGH_OUTAGE_AREA", f"{oh:.0f} h of grid interruptions in 12 months"))
    return out


def drivers(r):
    out = []
    if r["system_type"] == "solar_hybrid":
        out += hybrid_drivers(r)
    if r["system_type"] == "home_ups":
        out += ups_drivers(r)
    return out + common_drivers(r)


def tier(score):
    return "CALL THIS WEEK" if score >= 50 else "CALL THIS MONTH" if score >= 25 else "MONITOR" if score >= 10 else "HEALTHY"
