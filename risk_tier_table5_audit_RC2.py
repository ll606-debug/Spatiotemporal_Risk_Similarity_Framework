"""RC2: audit Table 5 (tab:Group-Level_ARI) tiers vs stated thresholds (>55, 48--55, <48)."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "review_results_RC2"
RESULTS.mkdir(parents=True, exist_ok=True)
OUTPUT = RESULTS / "risk_tier_table5_audit_RC2.xlsx"

# Values from submitted Table~\ref{tab:Group-Level_ARI} (manuscript black text unchanged).
TABLE5 = [
    ("All_Students", 49.83, 50.62, "Tier 1", "High modeled risk"),
    ("Economically_Disadvantaged", 59.06, 58.79, "Tier 1", "High modeled risk"),
    ("Female", 48.91, 50.93, "Tier 2", "Moderate risk"),
    ("Gifted", 13.85, 16.39, "Tier 3", "Lower modeled risk"),
    ("Hispanic", 55.65, 55.94, "Tier 1", "High modeled risk"),
    ("Male", 46.25, 48.38, "Tier 3", "Lower modeled risk"),
    ("Not_At-Risk", 40.98, 40.84, "Tier 3", "Lower modeled risk"),
    ("Not_Dyslexia", 48.65, 49.59, "Tier 3", "Lower modeled risk"),
    ("Not_EB_EL", 48.31, 48.19, "Tier 3", "Lower modeled risk"),
    ("Not_Economically_Disadvantaged", 40.34, 40.54, "Tier 3", "Lower modeled risk"),
    ("Not_Foster_Care", 49.21, 49.92, "Tier 2", "Moderate risk"),
    ("Not_Gifted", 55.61, 57.14, "Tier 1", "High modeled risk"),
    ("Not_Homeless", 49.15, 49.93, "Tier 2", "Moderate risk"),
    ("Not_Immigrant", 49.35, 49.98, "Tier 2", "Moderate risk"),
    ("Not_Migrant", 49.22, 50.10, "Tier 2", "Moderate risk"),
    ("Not_Military-Connected", 49.27, 49.81, "Tier 2", "Moderate risk"),
    ("Not_Section_504", 48.34, 49.31, "Tier 2", "Moderate risk"),
    ("Title1", 57.97, 57.50, "Tier 1", "High modeled risk"),
    ("White", 39.23, 34.58, "Tier 3", "Lower modeled risk"),
]


def tier_from_score(score: float) -> str:
    if score > 55:
        return "Tier 1"
    if score >= 48:
        return "Tier 2"
    return "Tier 3"


def main() -> None:
    rows = []
    for group, rural, urban, ms_tier, interp in TABLE5:
        for loc, score in (("Rural", rural), ("Urban", urban)):
            calc = tier_from_score(score)
            rows.append(
                {
                    "prediction_group": group,
                    "location": loc,
                    "baseline_risk_score": score,
                    "manuscript_tier": ms_tier,
                    "tier_rule_gt55_Tier1_48to55_Tier2_else_Tier3": calc,
                    "tier_matches_manuscript": calc == ms_tier,
                    "manuscript_interpretation": interp,
                }
            )
    df = pd.DataFrame(rows)
    mism = df[~df["tier_matches_manuscript"]].copy()
    summary = pd.DataFrame(
        [
            {"metric": "rows_checked", "value": len(df)},
            {"metric": "mismatches", "value": len(mism)},
            {
                "metric": "rule",
                "value": "Tier1 if score>55; Tier2 if 48<=score<=55; Tier3 if score<48",
            },
        ]
    )
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="summary", index=False)
        df.to_excel(writer, sheet_name="all_rows", index=False)
        mism.to_excel(writer, sheet_name="mismatches", index=False)
    print("Wrote", OUTPUT, f"({len(mism)} mismatches)")


if __name__ == "__main__":
    main()