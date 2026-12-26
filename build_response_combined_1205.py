"""Build response_to_reviewers_combined_1205.tex (1130 comments + 1205 manuscript notes)."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "paper_review"))

import build_combined_response_tex as builder  # noqa: E402

builder.ROOT = ROOT
builder.PORTAL_JSON = PKG.parent / "1203crsr" / "Paper_ReveiwComments_1130_Parsed.json"
if not builder.PORTAL_JSON.exists():
    builder.PORTAL_JSON = PKG / "Paper_ReveiwComments_1130_Parsed.json"
builder.MANUSCRIPT = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_1205.tex"
builder.DRAFT = ROOT / "paper_review" / "Point_by_Point_Response_DRAFT.md"
builder.TEMPLATE = ROOT / "response_to_reviewers_crsr.tex"
builder.OUTPUT = ROOT / "response_to_reviewers_combined_1205.tex"
OUTPUT_COPY = PKG / "response_to_reviewers_combined_1205.tex"

RC1_NOTE = (
    r"\textbf{1205 / RC1 package.} Major-revision Comment~(1)--(12) mapping and "
    r"evidence paths appear in blue in \texttt{Fnl\_main\_...\_1205.tex}; "
    r"rerunnable scripts are the \texttt{*\_RC1.py} suite with outputs in "
    r"\texttt{review\_results\_RC1/}."
)


def main() -> None:
    if not builder.PORTAL_JSON.exists():
        raise SystemExit("Missing Paper_ReveiwComments_1130_Parsed.json (run 1203crsr/parse_comments_1130.py)")
    if not builder.MANUSCRIPT.exists():
        raise SystemExit("Run build_manuscript_1205.py first")
    builder.build()
    shutil.copy2(builder.OUTPUT, OUTPUT_COPY)
    tex = builder.OUTPUT.read_text(encoding="utf-8")
    tex = tex.replace(
        "Paper\\_ReveiwComments\\_Parsed\\_crsr.json",
        "Paper\\_ReveiwComments\\_1130\\_Parsed.json (1205 Major Revision / RC1)",
        1,
    )
    if RC1_NOTE not in tex:
        tex = tex.replace(
            "Dear Editor and Reviewers,",
            RC1_NOTE + "\n\nDear Editor and Reviewers,",
            1,
        )
    builder.OUTPUT.write_text(tex, encoding="utf-8")
    OUTPUT_COPY.write_text(tex, encoding="utf-8")
    print(f"Wrote {builder.OUTPUT.name}")


if __name__ == "__main__":
    main()