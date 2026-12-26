"""Build Fnl_main_clean_editable_Springer_ScientificReport_1203.tex (blue blocks only; black prose unchanged)."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CRSR_MANUSCRIPT = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_crsr.tex"
OUT_ROOT = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_1203.tex"
OUT_FOLDER = Path(__file__).resolve().parent / "Fnl_main_clean_editable_Springer_ScientificReport_1203.tex"

BEGIN_END = re.compile(
    r"% BEGIN REVEIEW[^\n]*\n.*?\n% END REVEIEW[^\n]*\n",
    re.DOTALL,
)


def strip_non_response_blue(text: str) -> str:
    remove_patterns = (
        r"% BEGIN REVEIEW ONE PROPOSED[^\n]*\n.*?% END REVEIEW ONE PROPOSED[^\n]*\n",
        r"% BEGIN REVEIEW ONE CRSR SUMMARY\n.*?% END REVEIEW ONE CRSR SUMMARY\n",
        r"% BEGIN REVEIEW ONE METHOD NOTE[^\n]*\n.*?% END REVEIEW ONE METHOD NOTE[^\n]*\n",
        r"\\input\{paper_review/manuscript_portal_responses_supplement_crsr\.tex\}\n\n",
    )
    for pat in remove_patterns:
        text = re.sub(pat, "", text, flags=re.DOTALL)
    text = re.sub(
        r"\\par\\begingroup\\bfseries\\color\{blue\}\s*\n\\noindent\\textit\{Proposed table note.*?\n\\endgroup\n",
        "",
        text,
        flags=re.DOTALL,
    )
    return text


def normalize_review_markers(text: str) -> str:
    text = text.replace("*REVEIEW RESPONSE*", "*REVEIEW ONE RESPONSE *")
    text = text.replace("*REVEIEW ONE PROPOSED", "*REVEIEW ONE RESPONSE * %")  # safety
    text = re.sub(
        r"(\\noindent )\\textbf\{Reviewer 6 \(ATT-C-(\d+)\):",
        r"\1\\textbf{Reviewer 6 (ATT-C-\2) — ",
        text,
    )
    return text


def main() -> None:
    if not CRSR_MANUSCRIPT.exists():
        raise SystemExit(f"Missing {CRSR_MANUSCRIPT}")
    text = CRSR_MANUSCRIPT.read_text(encoding="utf-8")
    text = strip_non_response_blue(text)
    text = normalize_review_markers(text)
    n_blocks = len(BEGIN_END.findall(text))
    if n_blocks < 10:
        raise ValueError(f"Expected embedded review blocks; found {n_blocks}")
    header = (
        "% 1203 revision package — original black prose unchanged; "
        "new material in \\begingroup\\bfseries\\color{blue} with *REVEIEW ONE RESPONSE * markers.\n"
        "% Review comments sourced from Paper_ReveiwComments_1130.docx (comments only).\n"
    )
    if not text.startswith("% 1203 revision package"):
        text = header + text

    OUT_ROOT.write_text(text, encoding="utf-8")
    OUT_FOLDER.write_text(text, encoding="utf-8")
    n_blocks = len(BEGIN_END.findall(text))
    print(f"Wrote manuscript 1203 ({n_blocks} blue review blocks): {OUT_ROOT}")


if __name__ == "__main__":
    main()