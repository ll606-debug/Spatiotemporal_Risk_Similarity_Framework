"""Run RC2 evidence scripts -> review_results_RC2/."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = (
    "risk_tier_table5_audit_RC2.py",
    "data_panel_audit_RC2.py",
    "phase2code_ST_LLM_WGHTS_NODROP_ARI_Validation_ML_1114_RC2.py",
    "whatif_scenario_ari_RC2.py",
    "llm_output_audit_RC2.py",
    "peer_similarity_eval_RC2.py",
    "phase3code_ST_LLM_SIM_WGHTS_ST_RC2.py",
)


def main() -> int:
    gen = Path(__file__).resolve().parent / "generate_RC2_scripts.py"
    if not (ROOT / "data_panel_audit_RC2.py").exists():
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
    print("Results in", ROOT / "review_results_RC2")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())