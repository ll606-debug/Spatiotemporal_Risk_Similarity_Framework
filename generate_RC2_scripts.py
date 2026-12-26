"""Create *_RC2.py copies of reviewer evidence scripts (outputs -> review_results_RC2/)."""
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


def to_rc2(text: str) -> str:
    text = text.replace("review_results_crsr", "review_results_RC2")
    text = text.replace("review_results_RC1", "review_results_RC2")
    text = re.sub(r"([a-z0-9_]+)_crsr\.xlsx", r"\1_RC2.xlsx", text, flags=re.I)
    text = re.sub(r"([a-z0-9_]+)_RC1\.xlsx", r"\1_RC2.xlsx", text, flags=re.I)
    text = text.replace("_crsr.py", "_RC2.py")
    text = text.replace("_RC1.py", "_RC2.py")
    if "RC2 revision evidence" not in text[:800]:
        text = '"""RC2 revision evidence (copy of *_crsr.py; do not edit originals)."""\n' + text
    return text


def main() -> None:
    for name in SOURCES:
        src = ROOT / name
        if not src.exists():
            raise SystemExit(f"Missing {name}")
        dst = ROOT / name.replace("_crsr.py", "_RC2.py")
        dst.write_text(to_rc2(src.read_text(encoding="utf-8")), encoding="utf-8")
    print("Wrote", len(SOURCES), "RC2 script copies")


if __name__ == "__main__":
    main()