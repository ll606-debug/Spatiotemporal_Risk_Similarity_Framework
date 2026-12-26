"""RC45 revision evidence (Reviewer 4/5; do not edit *_crsr originals)."""
"""CRSR review: contextual peer similarity vs benchmarks (Equation 3 analogue)."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "review_results_RC45"
RESULTS.mkdir(parents=True, exist_ok=True)

INPUT = ROOT / "dataset_phase1_ready.xlsx"
OUTPUT = RESULTS / "peer_similarity_eval_RC45.xlsx"

W_DROP, W_RET, W_LOC = 0.33, 0.34, 0.33
QUERY_YEAR = 2024
QUERY_CAMPUS = 21902003  # numeric id for campus 021902003

df = pd.read_excel(INPUT, engine="openpyxl")
use = df[df["year"] == QUERY_YEAR].copy()
use = use.dropna(subset=["Campus_Dropout_2223", "Campus_Retention_2223", "Campus_Type"])
query = use[use["Campus"] == QUERY_CAMPUS]
if query.empty:
    raise SystemExit(f"Query campus {QUERY_CAMPUS} not found for year {QUERY_YEAR}")

q = query.iloc[0]
q_do = float(q["Campus_Dropout_2223"]) / 100.0
q_re = float(q["Campus_Retention_2223"]) / 100.0
q_loc = q["Campus_Type"]

peers = use[use["Campus"] != QUERY_CAMPUS].copy()
peers["do_frac"] = peers["Campus_Dropout_2223"] / 100.0
peers["re_frac"] = peers["Campus_Retention_2223"] / 100.0
peers["loc_match"] = (peers["Campus_Type"] == q_loc).astype(float)
peers["eq3_score"] = (
    W_LOC * peers["loc_match"]
    + W_DROP * (1 - (peers["do_frac"] - q_do).abs())
    + W_RET * (1 - (peers["re_frac"] - q_re).abs())
)

statewide_math = use["Math_SAT"].median()
same_loc_math = use.loc[use["Campus_Type"] == q_loc, "Math_SAT"].median()
peer5 = peers.nlargest(5, "eq3_score")
peer_median_math = peer5["Math_SAT"].median()

summary = pd.DataFrame([
    {"metric": "query_campus", "value": QUERY_CAMPUS},
    {"metric": "query_year", "value": QUERY_YEAR},
    {"metric": "n_candidates", "value": len(peers)},
    {"metric": "score_min", "value": peers["eq3_score"].min()},
    {"metric": "score_max", "value": peers["eq3_score"].max()},
    {"metric": "score_median", "value": peers["eq3_score"].median()},
    {"metric": "same_loc_n", "value": int((peers["loc_match"] == 1).sum())},
    {"metric": "same_loc_score_min", "value": peers.loc[peers["loc_match"] == 1, "eq3_score"].min()},
    {"metric": "same_loc_score_max", "value": peers.loc[peers["loc_match"] == 1, "eq3_score"].max()},
    {"metric": "statewide_median_math_sat", "value": statewide_math},
    {"metric": "same_location_median_math_sat", "value": same_loc_math},
    {"metric": "top5_peer_median_math_sat", "value": peer_median_math},
])

with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
    summary.to_excel(writer, sheet_name="summary", index=False)
    peer5[["Campus", "Campus_Type", "Math_SAT", "eq3_score", "loc_match"]].to_excel(
        writer, sheet_name="top5_peers", index=False
    )
    peers[["Campus", "Campus_Type", "Math_SAT", "eq3_score"]].nlargest(20, "eq3_score").to_excel(
        writer, sheet_name="top20_peers", index=False
    )

print("Wrote", OUTPUT)