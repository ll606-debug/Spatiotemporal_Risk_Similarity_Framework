"""RC45 revision evidence (Reviewer 4/5; do not edit *_crsr originals)."""
"""CRSR: panel counts, missingness, and annual coverage for reviewer data questions."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "review_results_RC45"
RESULTS.mkdir(parents=True, exist_ok=True)
INPUT = ROOT / "dataset_phase1_ready.xlsx"
OUTPUT = RESULTS / "data_panel_audit_RC45.xlsx"

COLS = {
    "year": "year",
    "campus": "Campus",
    "erw": "ERW_SAT",
    "math": "Math_SAT",
    "dropout": "Campus_Dropout_2223",
    "retention": "Campus_Retention_2223",
    "location": "Campus_Type",
}

df = pd.read_excel(INPUT, engine="openpyxl")
summary = []
summary.append({"metric": "total_rows", "value": len(df)})
summary.append({"metric": "total_columns", "value": len(df.columns)})
summary.append({"metric": "unique_campuses", "value": df[COLS["campus"]].nunique()})
summary.append({"metric": "year_min", "value": int(df[COLS["year"]].min())})
summary.append({"metric": "year_max", "value": int(df[COLS["year"]].max())})
summary.append({"metric": "duplicate_campus_year_keys",
                "value": int(df.duplicated(subset=[COLS["campus"], COLS["year"]]).sum())})

annual = (
    df.groupby(COLS["year"])
    .agg(
        campus_year_rows=(COLS["campus"], "count"),
        unique_campuses=(COLS["campus"], "nunique"),
        missing_erw_pct=(COLS["erw"], lambda s: 100 * s.isna().mean()),
        missing_math_pct=(COLS["math"], lambda s: 100 * s.isna().mean()),
        missing_dropout_pct=(COLS["dropout"], lambda s: 100 * s.isna().mean()),
        missing_retention_pct=(COLS["retention"], lambda s: 100 * s.isna().mean()),
        missing_location_pct=(COLS["location"], lambda s: 100 * s.isna().mean()),
    )
    .reset_index()
)

# campus 441165 / 1902001 trace
for campus in (1902001, 441165, 21902003):
    sub = df[df[COLS["campus"]] == campus].sort_values(COLS["year"])
    if not sub.empty:
        for _, r in sub.iterrows():
            summary.append({
                "metric": f"campus_{campus}_year_{int(r[COLS['year']])}_retention",
                "value": float(r[COLS["retention"]]) if pd.notna(r[COLS["retention"]]) else np.nan,
            })

with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
    pd.DataFrame(summary).to_excel(writer, sheet_name="summary", index=False)
    annual.to_excel(writer, sheet_name="annual_counts", index=False)
    df.head(20).to_excel(writer, sheet_name="sample_rows", index=False)

print("Wrote", OUTPUT)