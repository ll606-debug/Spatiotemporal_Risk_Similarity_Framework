"""Parse Paper_ReveiwComments_1130.docx — reviewer comments only (no author responses)."""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "paper_review"))

import parse_portal_reviews_crsr as portal  # noqa: E402

portal.ROOT = ROOT
portal.PORTAL_DOCX = ROOT / "Paper_ReveiwComments_1130.docx"
portal.OUT_DIR = Path(__file__).resolve().parent
portal.EXTRACTED = portal.OUT_DIR / "extracted_sources"

POLLUTION_END = (
    "Task1:",
    "Task:",
    "Runs the Group-Level",
    "python ",
    "Summary cards:",
    "The HTML report is written",
)


def parse_reviewer6_1130(paragraphs: list[str]) -> list[dict]:
    items = portal.parse_reviewer6(paragraphs)
    for item in items:
        if item["id"] != "R6-7":
            continue
        text = item["comment"]
        for marker in POLLUTION_END:
            if marker in text:
                text = text[: text.index(marker)].strip()
        item["comment"] = text
    return items


def main() -> None:
    if not portal.PORTAL_DOCX.exists():
        raise SystemExit(f"Missing {portal.PORTAL_DOCX}")
    paragraphs = portal.read_docx_paragraphs(portal.PORTAL_DOCX)
    out = portal.OUT_DIR
    out.mkdir(parents=True, exist_ok=True)
    portal.EXTRACTED.mkdir(parents=True, exist_ok=True)
    full_txt = out / "extracted_sources" / "Paper_ReveiwComments_1130_Full.txt"
    full_txt.write_text("\n".join(paragraphs), encoding="utf-8")

    all_items: list[dict] = []
    all_items.extend(portal.split_editor(paragraphs))
    all_items.extend(portal.parse_reviewer1(paragraphs))
    all_items.extend(portal.parse_reviewer2(paragraphs))
    all_items.extend(portal.parse_reviewer3(paragraphs))
    all_items.extend(portal.parse_reviewer4(paragraphs))
    all_items.extend(portal.parse_reviewer5(paragraphs))
    all_items.extend(parse_reviewer6_1130(paragraphs))

    json_path = out / "Paper_ReveiwComments_1130_Parsed.json"
    json_path.write_text(json.dumps(all_items, indent=2, ensure_ascii=False), encoding="utf-8")

    md_path = out / "Paper_ReveiwComments_1130_Parsed.md"
    portal.write_markdown.__doc__  # silence
    lines = [
        "# Paper_ReveiwComments_1130.docx — reviewer comments only",
        "",
        f"Source: `{portal.PORTAL_DOCX}`",
        "",
    ]
    current = None
    for item in all_items:
        if item["reviewer"] != current:
            current = item["reviewer"]
            lines.extend(["", f"## {current}", ""])
        rid = item.get("maps_to_response_id") or item["id"]
        lines.append(f"### {item['id']} → `{rid}`")
        lines.append("")
        lines.append(item["comment"])
        lines.append("")
    md_path.write_text("\n".join(lines), encoding="utf-8")

    manifest = out / "Paper_ReveiwComments_1130_Manifest.csv"
    with manifest.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["portal_id", "reviewer", "maps_to_response_id", "comment_preview"])
        writer.writeheader()
        for item in all_items:
            writer.writerow({
                "portal_id": item["id"],
                "reviewer": item["reviewer"],
                "maps_to_response_id": item.get("maps_to_response_id", ""),
                "comment_preview": item["comment"][:240].replace("\n", " "),
            })

    counts = {}
    for item in all_items:
        counts[item["reviewer"]] = counts.get(item["reviewer"], 0) + 1
    print(f"1130 parse: {len(all_items)} reviewer comment items from {len(paragraphs)} paragraphs")
    print("By reviewer:", counts)
    print("Wrote:", json_path, md_path, manifest)


if __name__ == "__main__":
    main()