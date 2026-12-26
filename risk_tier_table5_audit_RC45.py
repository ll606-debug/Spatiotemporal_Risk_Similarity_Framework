"""RC45: Table 5 tier audit (Reviewer 4 Table 5 / tier consistency)."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "review_results_RC45"
RESULTS.mkdir(parents=True, exist_ok=True)
OUTPUT = RESULTS / "risk_tier_table5_audit_RC45.xlsx"

TABLE5 = [
    ("All_Students", 49.83, 50.62, "Tier 1"),
    ("Economically_Disadvantaged", 59.06, 58.79, "Tier 1"),
    ("Female", 48.91, 50.93, "Tier 2"),
    ("Gifted", 13.85, 16.39, "Tier 3"),
    ("Hispanic", 55.65, 55.94, "Tier 1"),
    ("Male", 46.25, 48.38, "Tier 3"),
    ("Not_At-Risk", 40.98, 40.84, "Tier 3"),
    ("Not_Dyslexia", 48.65, 49.59, "Tier 3"),
    ("Not_EB_EL", 48.31, 48.19, "Tier 3"),
    ("Not_Economically_Disadvantaged", 40.34, 40.54, "Tier 3"),
    ("Not_Foster_Care", 49.21, 49.92, "Tier 2"),
    ("Not_Gifted", 55.61, 57.14, "Tier 1"),
    ("Not_Homeless", 49.15, 49.93, "Tier 2"),
    ("Not_Immigrant", 49.35, 49.98, "Tier 2"),
    ("Not_Migrant", 49.22, 50.10, "Tier 2"),
    ("Not_Military-Connected", 49.27, 49.81, "Tier 2"),
    ("Not_Section_504", 48.34, 49.31, "Tier 2"),
    ("Title1", 57.97, 57.50, "Tier 1"),
    ("White", 39.23, 34.58, "Tier 3"),
]


def tier(score: float) -> str:
    if score > 55:
        return "Tier 1"
    if score >= 48:
        return "Tier 2"
    return "Tier 3"


def main() -> None:
    rows = []
    for g, r, u, ms in TABLE5:
        for loc, sc in (("Rural", r), ("Urban", u)):
            calc = tier(sc)
            rows.append(
                {
                    "group": g,
                    "location": loc,
                    "score": sc,
                    "manuscript_tier": ms,
                    "rule_tier": calc,
                    "match": calc == ms,
                }
            )
    df = pd.DataFrame(rows)
    mism = df[~df["match"]]
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        pd.DataFrame({"mismatches": [len(mism)], "rows": [len(df)]}).to_excel(
            writer, sheet_name="summary", index=False
        )
        df.to_excel(writer, sheet_name="all_rows", index=False)
        mism.to_excel(writer, sheet_name="mismatches", index=False)
    print("Wrote", OUTPUT, len(mism), "mismatches")


if __name__ == "__main__":
    main()