"""Create *_RC45.py from *_crsr.py -> review_results_RC45/."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = (
    "data_panel_audit_crsr.py",
    "phase2code_ST_LLM_WGHTS_NODROP_ARI_Validation_ML_1114_crsr.py",
    "phase3code_ST_LLM_SIM_WGHTS_ST_crsr.py",
    "peer_similarity_eval_crsr.py",
    "whatif_scenario_ari_crsr.py",
    "llm_output_audit_crsr.py",
)


def to_rc45(text: str) -> str:
    for old in ("review_results_crsr", "review_results_RC1", "review_results_RC2"):
        text = text.replace(old, "review_results_RC45")
    text = re.sub(r"([a-z0-9_]+)_(?:crsr|RC1|RC2)\.xlsx", r"\1_RC45.xlsx", text, flags=re.I)
    text = re.sub(r"([a-z0-9_]+)_(?:crsr|RC1|RC2)\.py", r"\1_RC45.py", text, flags=re.I)
    if "RC45 revision evidence" not in text[:900]:
        text = '"""RC45 revision evidence (Reviewer 4/5; do not edit *_crsr originals)."""\n' + text
    return text


def main() -> None:
    for name in SOURCES:
        dst = ROOT / name.replace("_crsr.py", "_RC45.py")
        dst.write_text(to_rc45((ROOT / name).read_text(encoding="utf-8")), encoding="utf-8")
    print("Wrote", len(SOURCES), "RC45 scripts")


if __name__ == "__main__":
    main()