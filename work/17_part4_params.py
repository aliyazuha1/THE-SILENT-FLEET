"""STEP 7b - adds data-driven battery-life relation + sourced tariff/subsidy table to deliverables/data/params.json
LFP life: fleet regression  soh_slope(pts/month) = a + b * cycles_per_month   (hybrids, battery not replaced, n printed)."""
import os, sys, json
import numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W, OUT

P = os.path.join(OUT, "data", "params.json")
params = json.load(open(P))
U = pd.read_csv(os.path.join(W, "unit_risk.csv"), index_col=0)
H = U[(U.system_type == "solar_hybrid") & U.replaced_on.isna() & (U.cycles_pm > 0)].dropna(subset=["soh_slope_pm_clean"])
b, a = np.polyfit(H.cycles_pm, H.soh_slope_pm_clean, 1)
pred = a + b * H.cycles_pm
r2 = 1 - ((H.soh_slope_pm_clean - pred) ** 2).sum() / ((H.soh_slope_pm_clean - H.soh_slope_pm_clean.mean()) ** 2).sum()
print(f"n={len(H)} slope = {a:.3f} + {b:.4f} * cycles_pm  R2={r2:.2f}; cycles_pm range {H.cycles_pm.min():.1f}-{H.cycles_pm.max():.1f}")
params["lfp_life"] = {"a": round(float(a), 4), "b": round(float(b), 5), "n_units": int(len(H)), "r2": round(float(r2), 2),
                      "cycles_pm_min": round(float(H.cycles_pm.min()), 1), "cycles_pm_max": round(float(H.cycles_pm.max()), 1),
                      "note": "SOH points lost per month vs battery cycles per month, fitted on fleet hybrids (battery not replaced). End of life = SOH 80% (assumption)."}
params["lead_acid_life_months"] = 48
params["lead_acid_life_note"] = "ASSUMPTION: no SOH sensor on lead-acid units; 4 years typical for tubular batteries. Fleet UPS batteries are 16-40 months old."

json.dump(params, open(P, "w"), indent=2)
print("saved life params (tariff intentionally NOT written here; see sourced tariff step)")
