"""Validate Point_by_Point draft, combined tex, and manuscript blue-block coverage."""
from pathlib import Path
import re
import json
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "paper_review"))
from build_combined_response_tex import load_comments, load_notes, SECTIONS

DRAFT = ROOT / "paper_review" / "Point_by_Point_Response_DRAFT.md"
COMBINED = ROOT / "response_to_reviewers_combined_crsr.tex"
MANUSCRIPT = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_crsr.tex"
OUT = ROOT / "paper_review" / "coverage_audit_crsr.json"


def main():
    entries = load_comments()
    draft_ids = [e[0] for e in entries]
    tex = COMBINED.read_text(encoding="utf-8")
    tex_ids = re.findall(r"\\reviewcomment\{([^}]+)\}", tex)
    notes = load_notes(entries)

    section_counts = {}
    for prefix, title in SECTIONS:
        ids = [i for i in draft_ids if i.startswith(prefix)]
        section_counts[title] = {"expected": len(ids), "in_combined_tex": len([i for i in tex_ids if i.startswith(prefix)])}

    uncovered = [e[0] for e in entries if e[0] not in notes]
    report = {
        "draft_comment_count": len(draft_ids),
        "combined_tex_comment_count": len(tex_ids),
        "all_draft_ids_in_combined": sorted(draft_ids) == sorted(tex_ids),
        "missing_from_combined": sorted(set(draft_ids) - set(tex_ids)),
        "manuscript_embedded_note_comment_ids": len(notes),
        "comments_without_manuscript_blue_block": uncovered,
        "section_counts": section_counts,
        "six_reviewer_sections": list(section_counts.keys()),
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["all_draft_ids_in_combined"] else 1


if __name__ == "__main__":
    raise SystemExit(main())