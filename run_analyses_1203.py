"""Run evidence scripts; outputs copied to review_results_1203crsr."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = (
    "data_panel_audit_crsr.py",
    "phase2code_ST_LLM_WGHTS_NODROP_ARI_Validation_ML_1114_crsr.py",
    "phase3code_ST_LLM_SIM_WGHTS_ST_crsr.py",
    "peer_similarity_eval_crsr.py",
    "whatif_scenario_ari_crsr.py",
    "llm_output_audit_crsr.py",
)
SRC_RESULTS = ROOT / "review_results_crsr"
DST_RESULTS = ROOT / "review_results_1203crsr"


def main() -> int:
    for name in SCRIPTS:
        path = ROOT / name
        if not path.exists():
            print("SKIP missing", name)
            continue
        print("===", name, "===")
        rc = subprocess.call([sys.executable, str(path)], cwd=str(ROOT))
        if rc != 0:
            return rc
    DST_RESULTS.mkdir(parents=True, exist_ok=True)
    if SRC_RESULTS.exists():
        for item in SRC_RESULTS.glob("*"):
            target = DST_RESULTS / item.name
            if item.is_file():
                shutil.copy2(item, target)
        print(f"Copied results -> {DST_RESULTS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())