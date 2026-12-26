"""Run RC1 evidence scripts; outputs in review_results_RC1/."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = (
    "data_panel_audit_RC1.py",
    "phase2code_ST_LLM_WGHTS_NODROP_ARI_Validation_ML_1114_RC1.py",
    "phase3code_ST_LLM_SIM_WGHTS_ST_RC1.py",
    "peer_similarity_eval_RC1.py",
    "whatif_scenario_ari_RC1.py",
    "llm_output_audit_RC1.py",
)


def main() -> int:
    gen = Path(__file__).resolve().parent / "generate_RC1_scripts.py"
    if not (ROOT / "data_panel_audit_RC1.py").exists():
        subprocess.check_call([sys.executable, str(gen)], cwd=str(ROOT))
    for name in SCRIPTS:
        path = ROOT / name
        if not path.exists():
            print("SKIP missing", name)
            continue
        print("===", name, "===")
        rc = subprocess.call([sys.executable, str(path)], cwd=str(ROOT))
        if rc != 0:
            return rc
    print("Results in", ROOT / "review_results_RC1")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())