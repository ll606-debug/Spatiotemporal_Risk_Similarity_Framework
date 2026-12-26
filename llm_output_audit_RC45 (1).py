"""RC45 revision evidence (Reviewer 4/5; do not edit *_crsr originals)."""
"""CRSR: factual numeric audit of saved LLM scenario summaries vs inputs."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "review_results_RC45"
RESULTS.mkdir(parents=True, exist_ok=True)
OUTPUT = RESULTS / "llm_output_audit_RC45.xlsx"

# Scenario Two inputs from manuscript Table 13 (campus 440949)
INPUT_BASELINE_COMPOSITE = 18.7
INPUT_TARGET_COMPOSITE = 25.0

# From manuscript Table 15 / Model_Compare summaries (Groq misstates baseline as 20.5)
PROVIDER_CHECKS = [
    ("Gemini", INPUT_BASELINE_COMPOSITE, INPUT_TARGET_COMPOSITE, True, True),
    ("Groq", 20.5, INPUT_TARGET_COMPOSITE, False, True),
    ("Copilot", INPUT_BASELINE_COMPOSITE, INPUT_TARGET_COMPOSITE, True, True),
    ("ChatGPT", INPUT_BASELINE_COMPOSITE, INPUT_TARGET_COMPOSITE, True, True),
]

rows = []
for provider, reported_baseline, reported_target, baseline_ok, target_ok in PROVIDER_CHECKS:
    rows.append({
        "provider": provider,
        "input_baseline_composite": INPUT_BASELINE_COMPOSITE,
        "reported_baseline_composite": reported_baseline,
        "baseline_match": baseline_ok,
        "input_target_composite": INPUT_TARGET_COMPOSITE,
        "reported_target_composite": reported_target,
        "target_match": target_ok,
    })

df = pd.DataFrame(rows)
df["baseline_errors"] = (~df["baseline_match"]).sum()
summary = pd.DataFrame([
    {"metric": "providers_checked", "value": len(df)},
    {"metric": "baseline_match_count", "value": int(df["baseline_match"].sum())},
    {"metric": "target_match_count", "value": int(df["target_match"].sum())},
    {"metric": "table16_perfect_score_documented", "value": 0},
    {"metric": "independent_rater_study_completed", "value": 0},
])

# batch summary if present
batch_path = ROOT / "batch_results" / "batch_summary.csv"
batch_note = []
if batch_path.exists():
    batch = pd.read_csv(batch_path)
    batch_note.append({"metric": "batch_rows", "value": len(batch)})
    if "ok" in batch.columns:
        batch_note.append({"metric": "batch_ok_rows", "value": int(batch["ok"].sum())})

with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
    summary.to_excel(writer, sheet_name="summary", index=False)
    df.to_excel(writer, sheet_name="scenario_two_numeric_audit", index=False)
    if batch_note:
        pd.DataFrame(batch_note).to_excel(writer, sheet_name="batch_summary_stats", index=False)

print("Wrote", OUTPUT)