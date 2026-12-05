"""STEP 5a - explainable risk score per unit -> work/unit_risk.csv (rules live in sf_risk_rules.py)."""
import os, sys
import pandas as pd, polars as pl
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
from sf_config import W
from sf_risk_rules import drivers, tier

F = pd.read_csv(os.path.join(W, "unit_features.csv"), index_col=0)
X = pd.read_csv(os.path.join(W, "unit_extra.csv"), index_col=0)
S = pd.read_csv(os.path.join(W, "unit_signals.csv"), index_col=0)
ev = pl.read_parquet(os.path.join(W, "events_grid_interruption.parquet")).to_pandas()
ev = ev[ev.confidence.isin(["HIGH", "MEDIUM"])]
U = F.copy()
for extra in (X, S):  # drop columns already present so later tables never collide
    U = U.join(extra.drop(columns=[c for c in extra.columns if c in U.columns]))
U["e03_outage_events"] = ev[ev.e03_share > 0].groupby("device_id").size()
U["e03_outage_events"] = U.e03_outage_events.fillna(0)

rows = []
for did, r in U.iterrows():
    d = sorted(drivers(r), reverse=True)
    score = sum(p for p, _, _ in d)
    rows.append({"device_id": did, "score": score, "tier": tier(score), "drivers": ";".join(t for _, t, _ in d),
                 "evidence": " | ".join(f"[{t}] {e}" for _, t, e in d)})
U = U.join(pd.DataFrame(rows).set_index("device_id"))
U.to_csv(os.path.join(W, "unit_risk.csv"))
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 80); pd.set_option("display.max_rows", 100)
print(U.tier.value_counts().to_string())
print(U.sort_values("score", ascending=False)[["system_type", "model", "area", "score", "tier", "drivers"]].head(34).to_string())
