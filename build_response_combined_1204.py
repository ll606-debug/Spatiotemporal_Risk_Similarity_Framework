"""Build response_to_reviewers_combined_1204.tex from scratch (1130 comments + draft responses)."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "paper_review"))

import build_combined_response_tex as builder  # noqa: E402

builder.ROOT = ROOT
builder.PORTAL_JSON = PKG / "Paper_ReveiwComments_1130_Parsed.json"
builder.MANUSCRIPT = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_1204.tex"
builder.DRAFT = ROOT / "paper_review" / "Point_by_Point_Response_DRAFT.md"
builder.TEMPLATE = ROOT / "response_to_reviewers_crsr.tex"
builder.OUTPUT = ROOT / "response_to_reviewers_combined_1204.tex"
OUTPUT_COPY = PKG / "response_to_reviewers_combined_1204.tex"


def main() -> None:
    json_path = builder.PORTAL_JSON
    if not json_path.exists():
        raise SystemExit("Run parse_comments_1130.py first")
    if not builder.MANUSCRIPT.exists():
        raise SystemExit("Run build_manuscript_1204.py first")
    builder.build()
    shutil.copy2(builder.OUTPUT, OUTPUT_COPY)
    tex = builder.OUTPUT.read_text(encoding="utf-8")
    if "1130" not in tex and "1204" not in tex:
        tex = tex.replace(
            "Paper\\_ReveiwComments\\_Parsed\\_crsr.json",
            "Paper\\_ReveiwComments\\_1130\\_Parsed.json (1204 rebuild)",
            1,
        )
        builder.OUTPUT.write_text(tex, encoding="utf-8")
        OUTPUT_COPY.write_text(tex, encoding="utf-8")
    print(f"Wrote {builder.OUTPUT.name}")


if __name__ == "__main__":
    main()