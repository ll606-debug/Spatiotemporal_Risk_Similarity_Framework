"""Run RC45 evidence scripts."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = (
    "risk_tier_table5_audit_RC45.py",
    "data_panel_audit_RC45.py",
    "phase2code_ST_LLM_WGHTS_NODROP_ARI_Validation_ML_1114_RC45.py",
    "phase3code_ST_LLM_SIM_WGHTS_ST_RC45.py",
    "peer_similarity_eval_RC45.py",
    "whatif_scenario_ari_RC45.py",
    "llm_output_audit_RC45.py",
)


def main() -> int:
    gen = Path(__file__).parent / "generate_RC45_scripts.py"
    if not (ROOT / "data_panel_audit_RC45.py").exists():
        subprocess.check_call([sys.executable, str(gen)], cwd=str(ROOT))
    for name in SCRIPTS:
        p = ROOT / name
        if not p.exists():
            print("SKIP", name)
            continue
        print("===", name, "===")
        if subprocess.call([sys.executable, str(p)], cwd=str(ROOT)) != 0:
            return 1
    print("Done ->", ROOT / "review_results_RC45")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())