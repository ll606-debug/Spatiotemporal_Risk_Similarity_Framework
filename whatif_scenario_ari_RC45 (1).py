"""RC45 revision evidence (Reviewer 4/5; do not edit *_crsr originals)."""
"""CRSR review: Table 9 scenario arithmetic and risk-score propagation check."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "review_results_RC45"
RESULTS.mkdir(parents=True, exist_ok=True)

# Load Phase 2 risk components if available; else recompute minimal check from phase1
PHASE2 = RESULTS / "phase2_analytics_ARIVAL_ML_RC45.xlsx"
PHASE1 = ROOT / "dataset_phase1_ready.xlsx"
OUTPUT = RESULTS / "whatif_scenario_ari_RC45.xlsx"

CAMPUS = 1902001  # campus id for AICode 441165 in tables
YEAR = 2022
BASELINE_MATH = 496
BASELINE_PART = 63.0
SCENARIO_MATH = 516
SCENARIO_PART = 90.0
BASELINE_ERW = 513
PUBLISHED_ARI = 40.72

rows = [
    {"field": "campus", "baseline": CAMPUS, "scenario": CAMPUS},
    {"field": "year", "baseline": YEAR, "scenario": YEAR},
    {"field": "SAT_Participation", "baseline": BASELINE_PART, "scenario": SCENARIO_PART,
     "delta": SCENARIO_PART - BASELINE_PART},
    {"field": "Math_SAT", "baseline": BASELINE_MATH, "scenario": SCENARIO_MATH,
     "delta": SCENARIO_MATH - BASELINE_MATH},
    {"field": "ERW_SAT_held_fixed", "baseline": BASELINE_ERW, "scenario": BASELINE_ERW},
    {"field": "Total_SAT_derived", "baseline": BASELINE_ERW + BASELINE_MATH,
     "scenario": BASELINE_ERW + SCENARIO_MATH, "note": "derived sum, not forecast"},
    {"field": "published_ARI_Table9", "baseline": PUBLISHED_ARI, "scenario": PUBLISHED_ARI,
     "note": "fixed baseline reference in submitted table"},
]

if PHASE2.exists():
    df = pd.read_excel(PHASE2, sheet_name="full_dataset_with_metrics", engine="openpyxl")
    sub = df[(df["Campus"] == CAMPUS) & (df["year"] == YEAR)]
    if not sub.empty:
        r = sub.iloc[0]
        rows.append({"field": "phase2_risk_score_same_campus_year",
                     "baseline": float(r.get("risk_score", np.nan)),
                     "scenario": np.nan, "note": "from phase2_crsr run"})
        rows.append({"field": "Math_SAT_observed", "baseline": float(r.get("Math_SAT", np.nan)),
                     "scenario": SCENARIO_MATH})

scenario_df = pd.DataFrame(rows)

# Phase 4 default scorer behaviour on one-row frame (min-max on itself -> 0.5 components)
mini = pd.DataFrame([{
    "ERW_SAT": BASELINE_ERW, "Math_SAT": SCENARIO_MATH, "Above_TSI_Both_Rate": 27.6,
    "Part_Rate": SCENARIO_PART, "Campus_Dropout_2223": 5.4, "Campus_Retention_2223": 10.6,
    "Campus_Type": 41.0,
}])
for col in ["ERW_SAT", "Math_SAT", "Above_TSI_Both_Rate", "Part_Rate"]:
    s = pd.to_numeric(mini[col], errors="coerce")
    if s.max() == s.min():
        mini[f"{col}_norm"] = 0.5
    else:
        mini[f"{col}_norm"] = (s - s.min()) / (s.max() - s.min())
phase4_default_approx = 50.0  # equal normalized columns on single row -> ~50 per action plan

with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
    scenario_df.to_excel(writer, sheet_name="table9_reconstruction", index=False)
    pd.DataFrame([{
        "issue": "phase4_default_scorer_single_row",
        "approx_risk_index_0_100": phase4_default_approx,
        "matches_table9_40.72": False,
        "recommendation": "recompute with Phase 2 Equation 1 scorer and frozen reference",
    }]).to_excel(writer, sheet_name="scorer_mismatch_note", index=False)

print("Wrote", OUTPUT)