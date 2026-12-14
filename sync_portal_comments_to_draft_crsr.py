"""Replace **Review Comment** bodies in Point_by_Point_Response_DRAFT.md from portal parse."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DRAFT = ROOT / "paper_review" / "Point_by_Point_Response_DRAFT.md"
PORTAL = ROOT / "paper_review" / "Paper_ReveiwComments_Parsed_crsr.json"


def portal_to_draft_ids(items: list[dict]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for item in items:
        draft_id = item.get("maps_to_response_id") or item["id"]
        if draft_id in mapping and mapping[draft_id] != item["comment"]:
            # Prefer longer portal text if duplicate portal IDs map to same draft ID
            if len(item["comment"]) > len(mapping[draft_id]):
                mapping[draft_id] = item["comment"]
        else:
            mapping[draft_id] = item["comment"]
    return mapping


def main() -> None:
    if not PORTAL.exists():
        raise SystemExit(f"Run parse_portal_reviews_crsr.py first — missing {PORTAL}")
    portal = portal_to_draft_ids(json.loads(PORTAL.read_text(encoding="utf-8")))
    text = DRAFT.read_text(encoding="utf-8")
    changed = 0
    skipped = 0
    for draft_id, comment in sorted(portal.items()):
        pattern = re.compile(
            rf"(### {re.escape(draft_id)}\s*\n\s*\*\*Review Comment\*\*\s*\n)(.*?)(\n\s*\*\*Draft Author Response\*\*\s*\n)",
            re.S,
        )
        match = pattern.search(text)
        if not match:
            skipped += 1
            continue
        current = match.group(2).strip()
        new_comment = comment.strip()
        if current == new_comment:
            continue
        text = text[: match.start(2)] + new_comment + "\n" + text[match.start(3) :]
        changed += 1
    DRAFT.write_text(text, encoding="utf-8")
    print(f"Portal sync: {changed} review comments updated, {skipped} portal IDs had no draft block.")


if __name__ == "__main__":
    main()