"""Run all CRSR review-revision analysis scripts (originals untouched)."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = [
    "data_panel_audit_crsr.py",
    "phase2code_ST_LLM_WGHTS_NODROP_ARI_Validation_ML_1114_crsr.py",
    "phase3code_ST_LLM_SIM_WGHTS_ST_crsr.py",
    "peer_similarity_eval_crsr.py",
    "whatif_scenario_ari_crsr.py",
    "llm_output_audit_crsr.py",
]


def main():
    for name in SCRIPTS:
        path = ROOT / name
        if not path.exists():
            print(f"SKIP missing {name}")
            continue
        print(f"\n=== Running {name} ===")
        rc = subprocess.call([sys.executable, str(path)], cwd=str(ROOT))
        if rc != 0:
            print(f"FAILED {name} exit code {rc}")
            return rc
    print("\nAll CRSR review scripts completed. Outputs in review_results_crsr/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())