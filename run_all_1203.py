"""Full 1203 package: parse 1130 comments, optional analyses, manuscript + response TeX."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parent


def run(script: str) -> int:
    rc = subprocess.call([sys.executable, str(PKG / script)], cwd=str(PKG.parent))
    return rc


def main() -> int:
    steps = (
        "parse_comments_1130.py",
        "build_manuscript_1203.py",
        "build_response_combined_1203.py",
    )
    for step in steps:
        print("\n>>>", step)
        if run(step) != 0:
            return 1
    print("\n1203 package complete.")
    print("Manuscript: Fnl_main_clean_editable_Springer_ScientificReport_1203.tex")
    print("Response:   response_to_reviewers_combined_1203.tex")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())