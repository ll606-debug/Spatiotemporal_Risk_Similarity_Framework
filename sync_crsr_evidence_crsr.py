"""Append CRSR evidence sentences to draft responses; used before rebuilding combined tex."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
DRAFT = ROOT / "paper_review" / "Point_by_Point_Response_DRAFT.md"
MARKER = "\n\n**CRSR evidence (scripts run 27 Nov 2026):**\n"

EVIDENCE = {
    "ATT-C-2": "Holdout 2024 (n=1,549): Spearman full vs no-dropout/retention ARI = 0.981; full vs equal-weight = 0.250; top-decile overlap = 44.8%. Next-year validation (n=11,943): persistence MAE 0.499/2.002 vs ARI 1.223/3.712 for dropout/retention. Source: `phase2code_ST_LLM_WGHTS_NODROP_ARI_Validation_ML_1114_crsr.py`, `review_results_crsr/phase2_analytics_ARIVAL_ML_crsr.xlsx`.",
    "ATT-C-3": "Campus 021902003 (2024): similarity scores 0.351--0.997; top-5 peer Math SAT median 534 vs statewide 490. Source: `peer_similarity_eval_crsr.py`.",
    "ATT-C-4": "Forecast baselines and bootstrap CIs added; pipeline ablation still design-only. Source: `phase3code_ST_LLM_SIM_WGHTS_ST_crsr.py`.",
    "ATT-C-5": "Test 2023: ACT ±1 accuracy 33.5% (KNN ERW) vs 100% under ±20; RF ERW MAE 24.0 vs KNN 30.35, bootstrap CI [5.21, 7.57]. Source: `phase3code_ST_LLM_SIM_WGHTS_ST_crsr.py`.",
    "ATT-C-6": "Table 9 user assumptions reproduced; Phase 4 default scorer ≈50 vs published 40.72 baseline reference. Source: `whatif_scenario_ari_crsr.py`.",
    "ATT-C-7": "Scenario Two: Groq baseline 20.5 vs input 18.7; 3/4 providers match baseline. No independent rater study. Source: `llm_output_audit_crsr.py`.",
    "ATT-A-M1": "Same ARI sensitivity workbook as ATT-C-2; weights tuned on all years in current script—development-only retuning still required for submission.",
    "ATT-A-M4": "Processed panel: 14,301 rows, 1,966 campuses, 2016--2024; zero duplicate campus-year keys in `dataset_phase1_ready.xlsx`. Source: `data_panel_audit_crsr.py`.",
    "ATT-A-M5": "CRSR forecast run adds persistence/campus-mean baselines and target-specific tolerances; see ATT-C-5 metrics.",
    "R2-1": "See ATT-C-2 CRSR ARI sensitivity and next-year validation.",
    "R2-4": "See ATT-C-5 CRSR forecast metrics and bootstrap CI.",
    "R2-5": "Tier audit unchanged; forecast scale issue documented in CRSR phase3 metrics (`accuracy_legacy_pm20` vs `accuracy_pct`).",
    "R4-D1.1": "See ATT-A-M4 CRSR data panel audit.",
    "R4-D3.1": "Persistence ERW SAT test MAE 2.06 vs RF 24.00 on same 2023 rows in CRSR run.",
    "R4-D3.2": "KNN k=5, train 2016--2021, val 2022, test 2023 documented in `phase3code_ST_LLM_SIM_WGHTS_ST_crsr.py`.",
    "R4-W4": "See ATT-C-5.",
    "R4-W1": "See ATT-C-2.",
    "R5-6": "ARI sensitivity + forecast CRSR outputs jointly address risk/forecast concerns.",
    "R5-5": "See ATT-C-6 and ATT-C-7.",
    "ED-2": "CRSR analysis scripts archived locally under `*_crsr.py` with outputs in `review_results_crsr/`; Zenodo DOI deposit still pending author action.",
}


def main():
    text = DRAFT.read_text(encoding="utf-8")
    changed = 0
    for cid, sentence in EVIDENCE.items():
        pat = re.compile(
            rf"(### {re.escape(cid)}\s*\n\s*\*\*Review Comment\*\*\s*\n.*?"
            rf"\*\*Draft Author Response\*\*\s*\n)(.*?)"
            rf"(\n\*\*Revision target, not a completed change:\*\*)",
            re.S,
        )
        block = pat.search(text)
        if not block:
            print("WARN: no block for", cid)
            continue
        body = block.group(2)
        if MARKER.strip() in body and sentence in body:
            continue
        # remove old CRSR marker block if present
        body = re.sub(r"\n\*\*CRSR evidence \(scripts run.*?(?=\n\*\*Revision target)", "", body, flags=re.S)
        new_body = body.rstrip() + MARKER + sentence + "\n"
        text = text[: block.start(2)] + new_body + text[block.start(3) :]
        changed += 1
    DRAFT.write_text(text, encoding="utf-8")
    print(f"Updated {changed} draft items with CRSR evidence.")


if __name__ == "__main__":
    main()