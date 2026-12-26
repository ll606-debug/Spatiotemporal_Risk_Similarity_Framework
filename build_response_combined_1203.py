"""Build response_to_reviewers_combined_1203.tex from 1130 comments + draft responses."""
from __future__ import annotations

import json
import re
import sys
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "paper_review"))

import build_combined_response_tex as builder  # noqa: E402

builder.ROOT = ROOT
builder.PORTAL_JSON = PKG / "Paper_ReveiwComments_1130_Parsed.json"
builder.MANUSCRIPT = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_1203.tex"
builder.DRAFT = ROOT / "paper_review" / "Point_by_Point_Response_DRAFT.md"
builder.TEMPLATE = ROOT / "response_to_reviewers_crsr.tex"
builder.OUTPUT = ROOT / "response_to_reviewers_combined_1203.tex"
OUTPUT_COPY = PKG / "response_to_reviewers_combined_1203.tex"


def sync_draft_comments_from_1130() -> int:
    """Update **Review Comment** in draft from 1130 JSON (ignore docx author responses)."""
    items = json.loads(builder.PORTAL_JSON.read_text(encoding="utf-8"))
    portal = {}
    for item in items:
        key = item.get("maps_to_response_id") or item["id"]
        if key not in portal or len(item["comment"]) > len(portal[key]):
            portal[key] = item["comment"]
    text = builder.DRAFT.read_text(encoding="utf-8")
    changed = 0
    for draft_id, comment in portal.items():
        pattern = re.compile(
            rf"(### {re.escape(draft_id)}\s*\n\s*\*\*Review Comment\*\*\s*\n)(.*?)(\n\s*\*\*Draft Author Response\*\*\s*\n)",
            re.S,
        )
        match = pattern.search(text)
        if not match or match.group(2).strip() == comment.strip():
            continue
        text = text[: match.start(2)] + comment.strip() + "\n" + text[match.start(3) :]
        changed += 1
    if changed:
        builder.DRAFT.write_text(text, encoding="utf-8")
    return changed


def main() -> None:
    if not builder.PORTAL_JSON.exists():
        raise SystemExit("Run parse_comments_1130.py first")
    if not builder.MANUSCRIPT.exists():
        raise SystemExit("Run build_manuscript_1203.py first")
    n = sync_draft_comments_from_1130()
    print(f"Draft review comments updated from 1130: {n}")
    builder.build()
    shutil.copy2(builder.OUTPUT, OUTPUT_COPY)
    print(f"Also wrote: {OUTPUT_COPY}")


if __name__ == "__main__":
    main()