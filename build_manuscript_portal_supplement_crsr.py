"""Build LaTeX supplement: blue portal-synchronized responses for comments without inline blocks."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "paper_review"))
from build_combined_response_tex import ESCAPES, load_comments, load_notes

DRAFT = ROOT / "paper_review" / "Point_by_Point_Response_DRAFT.md"
PORTAL = ROOT / "paper_review" / "Paper_ReveiwComments_Parsed_crsr.json"
OUT = ROOT / "paper_review" / "manuscript_portal_responses_supplement_crsr.tex"
MANUSCRIPT = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_crsr.tex"
INPUT_MARKER = r"\input{paper_review/manuscript_portal_responses_supplement_crsr.tex}"


def plain_tex(text: str) -> str:
    return "".join(ESCAPES.get(char, char) for char in text)


def strip_crsr_marker(response: str) -> str:
    return re.sub(r"\n\*\*CRSR evidence \(scripts run[^\n]*\*\*\n.*", "", response, flags=re.S).strip()


def portal_comments() -> dict[str, str]:
    items = json.loads(PORTAL.read_text(encoding="utf-8"))
    out: dict[str, str] = {}
    for item in items:
        key = item.get("maps_to_response_id") or item["id"]
        out[key] = item["comment"]
    return out


def section_title(comment_id: str) -> str:
    if comment_id.startswith("ED-"):
        return f"Editor comment {comment_id[3:]}"
    if comment_id.startswith("ATT-A-"):
        return f"Reviewer 1 (portal attachment) {comment_id[6:]}"
    if comment_id.startswith("ATT-B-"):
        return f"Reviewer 3 {comment_id[6:]}"
    if comment_id.startswith("ATT-C-"):
        return f"Reviewer 6 {comment_id[6:]}"
    if comment_id.startswith("R2-"):
        return f"Reviewer 2 point {comment_id[3:]}"
    if comment_id.startswith("R4-"):
        return f"Reviewer 4 {comment_id[3:]}"
    if comment_id.startswith("R5-"):
        return f"Reviewer 5 point {comment_id[3:]}"
    return comment_id


def build() -> None:
    entries = load_comments()
    notes = load_notes(entries)
    embedded = set(notes.keys())
    portal = portal_comments()

    lines = [
        "% AUTO-GENERATED — run paper_review/build_manuscript_portal_supplement_crsr.py",
        "% Portal-synchronized reviewer comments and draft responses (blue only).",
        r"\section{Portal-synchronized point-by-point responses (supplement)}",
        r"\begingroup\color{blue}",
        (
            r"\noindent\textit{Source: \texttt{Paper\_ReveiwComments.docx} via "
            r"\texttt{parse\_portal\_reviews\_crsr.py}. Original manuscript prose is unchanged; "
            r"this supplement holds responses for comments not yet embedded inline.}\par\medskip"
        ),
    ]
    count = 0
    for comment_id, _comment, response, _locations in entries:
        if comment_id in embedded:
            continue
        review = portal.get(comment_id, _comment).strip()
        body = strip_crsr_marker(response)
        lines.append(rf"\subsection*{{{plain_tex(section_title(comment_id))} (\texttt{{{plain_tex(comment_id)}}})}}")
        lines.append(r"\noindent\textbf{Reviewer comment (portal).}\par")
        lines.append(plain_tex(review) + r"\par\medskip")
        lines.append(r"\noindent\textbf{Draft author response.}\par")
        lines.append(plain_tex(body) + r"\par\medskip")
        count += 1
    lines.append(r"\endgroup")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    ms = MANUSCRIPT.read_text(encoding="utf-8")
    if INPUT_MARKER not in ms:
        ms = ms.replace(r"\end{document}", INPUT_MARKER + "\n\n\\end{document}")
        MANUSCRIPT.write_text(ms, encoding="utf-8")
        print(f"Inserted {INPUT_MARKER} into manuscript.")
    print(f"{OUT.name}: {count} supplement blocks.")


if __name__ == "__main__":
    build()