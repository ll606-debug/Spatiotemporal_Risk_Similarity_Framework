"""
Parse the full Springer Nature portal scrape:
  ../Paper_ReveiwComments.docx

Outputs:
  paper_review/extracted_sources/Paper_ReveiwComments_Full.txt
  paper_review/Paper_ReveiwComments_Parsed_crsr.json
  paper_review/Paper_ReveiwComments_Parsed_crsr.md
  paper_review/Paper_ReveiwComments_Portal_Manifest_crsr.csv
"""
from __future__ import annotations

import csv
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORTAL_DOCX = ROOT / "Paper_ReveiwComments.docx"
OUT_DIR = Path(__file__).resolve().parent
EXTRACTED = OUT_DIR / "extracted_sources"

PORTAL_STOP_MARKERS = (
    "How to submit your revision",
    "Your privacy choices",
    "Progress so far",
    "Need help?",
)

SKIP_PREFIXES = (
    "skip to content",
    "Notifications",
    "Action needed",
    "Last update:",
    "You need to make revisions",
    "Your reviewers have provided",
    "We recommend submitting",
    "Feedback from the",
    "Read editor",
    "Read reviewer's",
    "Attachment(s):",
    "Download Reviewer",
    "Support contact:",
    "Submission ID:",
    "Reviewer Comments",
)


def read_docx_paragraphs(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        document = ET.fromstring(archive.read("word/document.xml"))
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paragraphs = []
    for paragraph in document.findall(".//w:p", ns):
        text = "".join(node.text or "" for node in paragraph.findall(".//w:t", ns)).strip()
        if text:
            paragraphs.append(text)
    return paragraphs


def strip_rsp_and_tasks(text: str) -> tuple[str, list[str]]:
    """Remove author RSP/Task notes; return cleaned reviewer text and author notes."""
    author_notes: list[str] = []
    for prefix in ("RSP:", "Task:", "Task1:"):
        while prefix in text:
            idx = text.index(prefix)
            # capture until next numbered item pattern at line start or end
            rest = text[idx + len(prefix) :]
            match = re.search(r"(?=\d+\.\s+[A-Z]|\Z)", rest)
            segment = prefix + rest[: match.start() if match else len(rest)].strip()
            author_notes.append(segment)
            text = (text[:idx] + rest[match.start() if match else len(rest) :]).strip()
    text = re.sub(r"\s+", " ", text).strip()
    return text, author_notes


def split_editor(paragraphs: list[str]) -> list[dict]:
    blob = ""
    for line in paragraphs:
        if line.startswith("Dear Dr Singh"):
            blob = line
            break
    items: list[dict] = []
    ed1_end = blob.find("Please note that if your manuscript")
    if ed1_end > 0:
        items.append({
            "id": "ED-1",
            "reviewer": "Editor",
            "comment": blob[:ed1_end].replace("Dear Dr Singh,Your manuscript, \"A Spatiotemporal Risk Similarity Framework with LLM-Driven Agents for Educational Decision Support\", has now been assessed.", "").strip(),
            "author_notes": [],
            "maps_to_response_id": "ED-1",
        })
    ed2_start = ed1_end
    ed2_end = blob.find('Editor Comments"')
    if ed2_start >= 0 and ed2_end > ed2_start:
        items.append({
            "id": "ED-2",
            "reviewer": "Editor",
            "comment": blob[ed2_start:ed2_end].strip(),
            "author_notes": [],
            "maps_to_response_id": "ED-2",
        })
    ed3_start = blob.find("After careful evaluation by the editors and reviewers")
    ed3_end = blob.find('"-Le Liang')
    if ed3_start >= 0:
        comment = blob[ed3_start:ed3_end if ed3_end > ed3_start else len(blob)].strip().strip('"')
        items.append({
            "id": "ED-3",
            "reviewer": "Editor",
            "comment": comment,
            "author_notes": [],
            "maps_to_response_id": "ED-3",
        })
    try:
        submit_idx = next(i for i, p in enumerate(paragraphs) if p == "How to submit your revision")
        submit_blob = " ".join(paragraphs[submit_idx : submit_idx + 3])
        if submit_blob:
            items.append({
                "id": "ED-4",
                "reviewer": "Editor",
                "comment": submit_blob.replace("How to submit your revision ", "").strip(),
                "author_notes": [],
                "maps_to_response_id": "ED-4",
            })
    except StopIteration:
        pass
    return items


def section_slice(paragraphs: list[str], start_label: str, end_labels: tuple[str, ...]) -> list[str]:
    start = next(i for i, p in enumerate(paragraphs) if p == start_label or p.startswith(start_label))
    end = len(paragraphs)
    for label in end_labels:
        try:
            pos = next(i for i, p in enumerate(paragraphs[start + 1 :], start + 1) if p == label)
            end = min(end, pos)
        except StopIteration:
            pass
    return paragraphs[start:end]


def parse_reviewer1(paragraphs: list[str]) -> list[dict]:
    section = section_slice(paragraphs, "Reviewer 1", ("Reviewer 2",))
    items: list[dict] = []
    general_end = section.index("Major Comments")
    general = "\n".join(section[general_end - 4 : general_end]).strip()
    items.append({"id": "R1-G", "reviewer": "Reviewer 1", "comment": general, "author_notes": []})

    major_start = section.index("Major Comments") + 1
    minor_start = section.index("Minor Comments")
    final_start = section.index("Final Assessment")

    major_lines = section[major_start:minor_start]
    major_text = "\n".join(major_lines)
    starts = list(re.finditer(r"(?m)^(\d+)\.\s+", major_text))
    for i, match in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(major_text)
        block = major_text[match.start() : end].strip()
        cleaned, notes = strip_rsp_and_tasks(block)
        items.append({
            "id": f"R1-M{match.group(1)}",
            "reviewer": "Reviewer 1",
            "comment": cleaned,
            "author_notes": notes,
            "maps_to_response_id": f"ATT-A-M{match.group(1)}",
        })

    minor_lines = section[minor_start + 1 : final_start]
    for n, line in enumerate(minor_lines, 1):
        if not line.strip() or line.startswith("RSP:"):
            continue
        cleaned, notes = strip_rsp_and_tasks(line)
        if cleaned:
            items.append({
                "id": f"R1-m{n}",
                "reviewer": "Reviewer 1",
                "comment": cleaned,
                "author_notes": notes,
                "maps_to_response_id": f"ATT-A-m{n}",
            })

    final_text = "\n".join(section[final_start:]).strip()
    for marker in PORTAL_STOP_MARKERS:
        if marker in final_text:
            final_text = final_text.split(marker, 1)[0].strip()
    cleaned, notes = strip_rsp_and_tasks(final_text)
    items.append({
        "id": "R1-F",
        "reviewer": "Reviewer 1",
        "comment": cleaned,
        "author_notes": notes,
        "maps_to_response_id": "ATT-A-F",
    })
    return items


def parse_reviewer2(paragraphs: list[str]) -> list[dict]:
    section = section_slice(paragraphs, "Reviewer 2", ("Reviewer 3",))
    blob = " ".join(line for line in section if line != "Reviewer 2" and not line.startswith("Download"))
    # Portal merges numbered points (e.g. "...help.2. Phase"); reject false splits from "10-11." or "48."
    markers = list(re.finditer(r"(?<=\.)(?=[1-5]\.\s+[A-Z])", blob))
    items: list[dict] = []
    splits = [0] + [m.start() for m in markers]
    for i, start in enumerate(splits):
        end = splits[i + 1] if i + 1 < len(splits) else len(blob)
        block = blob[start:end].strip()
        num_match = re.match(r"^(\d+)\.", block)
        if not num_match:
            continue
        items.append({
            "id": f"R2-{num_match.group(1)}",
            "reviewer": "Reviewer 2",
            "comment": block,
            "author_notes": [],
            "maps_to_response_id": f"R2-{num_match.group(1)}",
        })
    return items


def parse_reviewer3(paragraphs: list[str]) -> list[dict]:
    section = section_slice(paragraphs, "Reviewer 3", ("Reviewer 4",))
    blob = "\n".join(section)
    assessment_end = blob.find("comment1:")
    if assessment_end > 0:
        overall = blob[:assessment_end].replace("Reviewer 3", "").strip()
        items = [{"id": "R3-G", "reviewer": "Reviewer 3", "comment": overall, "author_notes": [], "maps_to_response_id": "ATT-B-G"}]
    else:
        items = []
    for m in re.finditer(r"comment(\d+):\s*", blob):
        num = m.group(1)
        start = m.end()
        nxt = re.search(rf"comment{int(num) + 1}:", blob[start:])
        end = start + nxt.start() if nxt else len(blob)
        comment = blob[start:end].strip()
        items.append({
            "id": f"R3-{num}",
            "reviewer": "Reviewer 3",
            "comment": comment,
            "author_notes": [],
            "maps_to_response_id": f"ATT-B-{num}",
        })
    return items


def parse_reviewer4(paragraphs: list[str]) -> list[dict]:
    section = section_slice(paragraphs, "Reviewer 4", ("Reviewer 5",))
    blob = " ".join(line for line in section if line != "Reviewer 4")
    items: list[dict] = []
    if "Strengths" in blob:
        overall, rest = blob.split("Strengths", 1)
        items.append({"id": "R4-G", "reviewer": "Reviewer 4", "comment": overall.strip(), "author_notes": [], "maps_to_response_id": "R4-G"})
        if "Weaknesses" in rest:
            strengths, rest = rest.split("Weaknesses", 1)
            items.append({"id": "R4-S", "reviewer": "Reviewer 4", "comment": "Strengths\n" + strengths.strip(), "author_notes": [], "maps_to_response_id": "R4-S"})
        if "Detailed comments:" in rest:
            weaknesses, detailed = rest.split("Detailed comments:", 1)
            w_markers = list(re.finditer(r"W(\d+)\.\s+", weaknesses))
            for idx, w in enumerate(w_markers):
                w_end = w_markers[idx + 1].start() if idx + 1 < len(w_markers) else len(weaknesses)
                items.append({
                    "id": f"R4-W{w.group(1)}",
                    "reviewer": "Reviewer 4",
                    "comment": weaknesses[w.start():w_end].strip(),
                    "author_notes": [],
                    "maps_to_response_id": f"R4-W{w.group(1)}",
                })
            categories = [
                "Data and preprocessing",
                "Risk Index: Eq. 1",
                "Forecasting (Phase 3)",
                "Similarity benchmarking (Phase 4)",
                "What-If and Intervention agents (Phases 5–6)",
                "LLM evaluation",
            ]
            for cat_no, heading in enumerate(categories, 1):
                if heading not in detailed:
                    continue
                body = detailed.split(heading, 1)[1]
                for next_h in categories[cat_no:]:
                    if next_h in body:
                        body = body.split(next_h, 1)[0]
                        break
                bullets = [
                    b.strip().lstrip("-").strip()
                    for b in re.split(r"(?<=[\.\?])\s*-\s+(?=[A-Z])", body)
                    if b.strip()
                ]
                for b_no, bullet in enumerate(bullets, 1):
                    items.append({
                        "id": f"R4-D{cat_no}.{b_no}",
                        "reviewer": "Reviewer 4",
                        "comment": f"{heading}:\n{bullet}",
                        "author_notes": [],
                        "maps_to_response_id": f"R4-D{cat_no}.{b_no}",
                    })
    return items


def parse_reviewer5(paragraphs: list[str]) -> list[dict]:
    section = section_slice(paragraphs, "Reviewer 5", ("Reviewer 6",))
    blob = " ".join(line for line in section if line != "Reviewer 5")
    anchors = [
        ("R5-1", "Recommendation:"),
        ("R5-2", "Although four systems"),
        ("R5-3", "More importantly,"),
        ("R5-4", "The selection of LLMs"),
        ("R5-5", "There are also serious"),
        ("R5-6", "Finally, the construction"),
        ("R5-7", "These issues affect"),
    ]
    positions = []
    for cid, needle in anchors:
        if needle in blob:
            positions.append((cid, blob.index(needle)))
    positions.sort(key=lambda x: x[1])
    items = []
    for i, (cid, start) in enumerate(positions):
        end = positions[i + 1][1] if i + 1 < len(positions) else len(blob)
        items.append({
            "id": cid,
            "reviewer": "Reviewer 5",
            "comment": blob[start:end].strip(),
            "author_notes": [],
            "maps_to_response_id": cid,
        })
    return items


def parse_reviewer6(paragraphs: list[str]) -> list[dict]:
    section = section_slice(paragraphs, "Reviewer 6", ("How to submit your revision",))
    paras = [p for p in section if not p.startswith("Download") and p != "Reviewer 6" and not p.startswith("Attachment")]
    if not paras:
        return []
    body = "\n".join(paras)
    intro_end = body.find("The primary contribution appears to be")
    if intro_end < 0:
        raise ValueError("Reviewer 6 intro boundary not found")
    items = [{
        "id": "R6-G",
        "reviewer": "Reviewer 6",
        "comment": body[:intro_end].strip(),
        "author_notes": [],
        "maps_to_response_id": "ATT-C-G",
    }]
    anchors = [
        ("R6-1", "ATT-C-1", "The primary contribution appears to be", "The Academic Risk Index is central"),
        ("R6-2", "ATT-C-2", "The Academic Risk Index is central", "The similarity score in Equation (3)"),
        ("R6-3", "ATT-C-3", "The similarity score in Equation (3)", "Although the paper reports forecasting"),
        ("R6-4", "ATT-C-4", "Although the paper reports forecasting", "5. Inconsistencies"),
        ("R6-5", "ATT-C-5", "5. Inconsistencies", "One of the most significant concerns involves the What-If Engine"),
        ("R6-6", "ATT-C-6", "One of the most significant concerns involves the What-If Engine", "The evaluation of LLM-generated recommendations"),
        ("R6-7", "ATT-C-7", "The evaluation of LLM-generated recommendations", None),
    ]
    for portal_id, draft_id, start_needle, end_needle in anchors:
        if start_needle not in body:
            continue
        start = body.index(start_needle)
        end = body.index(end_needle, start) if end_needle and end_needle in body[start:] else len(body)
        chunk = body[start:end]
        cleaned, notes = strip_rsp_and_tasks(chunk)
        # Drop author-note fragments that leaked when RSP sat on the same line as concern 4/5
        if cleaned.startswith("Risk Index, similarity-based benchmarking"):
            continue
        if len(cleaned) < 80:
            continue
        items.append({
            "id": portal_id,
            "reviewer": "Reviewer 6",
            "comment": cleaned.strip(),
            "author_notes": notes,
            "maps_to_response_id": draft_id,
        })
    return items


def write_docx(path: Path, all_items: list[dict]) -> None:
    from docx import Document
    from docx.shared import Pt, RGBColor

    document = Document()
    document.add_heading("Paper_ReveiwComments.docx — Structured Review Comments", level=0)
    document.add_paragraph(f"Source: {PORTAL_DOCX}")
    document.add_paragraph(
        "Reviewer comments only. Author RSP:/Task: notes appear separately where present."
    )
    current = None
    for item in all_items:
        if item["reviewer"] != current:
            current = item["reviewer"]
            document.add_heading(current, level=1)
        title = item["id"]
        if item.get("maps_to_response_id"):
            title += f"  (maps to {item['maps_to_response_id']})"
        document.add_heading(title, level=2)
        para = document.add_paragraph(item["comment"])
        para.style.font.size = Pt(11)
        if item.get("author_notes"):
            note_heading = document.add_paragraph("Author notes in portal doc (not reviewer text):")
            note_heading.runs[0].italic = True
            note_heading.runs[0].font.color.rgb = RGBColor(0x88, 0x44, 0x00)
            for note in item["author_notes"]:
                document.add_paragraph(note, style="List Bullet")
    document.save(path)


def write_markdown(path: Path, all_items: list[dict]) -> None:
    lines = [
        "# Paper_ReveiwComments.docx — Parsed Review Comments",
        "",
        f"Source: `{PORTAL_DOCX}`",
        "",
        "Author `RSP:` / `Task:` notes are listed separately; they are not reviewer comments.",
        "",
    ]
    current = None
    for item in all_items:
        if item["reviewer"] != current:
            current = item["reviewer"]
            lines.extend(["", f"## {current}", ""])
        lines.append(f"### {item['id']}" + (f" → maps to `{item.get('maps_to_response_id')}`" if item.get("maps_to_response_id") else ""))
        lines.append("")
        lines.append("**Review comment (portal, cleaned)**")
        lines.append("")
        lines.append(item["comment"])
        if item.get("author_notes"):
            lines.append("")
            lines.append("**Author notes in portal doc (not reviewer text)**")
            lines.append("")
            for note in item["author_notes"]:
                lines.append(f"- {note}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    if not PORTAL_DOCX.exists():
        raise SystemExit(f"Missing {PORTAL_DOCX}")
    paragraphs = read_docx_paragraphs(PORTAL_DOCX)

    EXTRACTED.mkdir(parents=True, exist_ok=True)
    full_txt = OUT_DIR / "extracted_sources" / "Paper_ReveiwComments_Full.txt"
    full_txt.write_text("\n".join(paragraphs), encoding="utf-8")

    all_items: list[dict] = []
    all_items.extend(split_editor(paragraphs))
    all_items.extend(parse_reviewer1(paragraphs))
    all_items.extend(parse_reviewer2(paragraphs))
    all_items.extend(parse_reviewer3(paragraphs))
    all_items.extend(parse_reviewer4(paragraphs))
    all_items.extend(parse_reviewer5(paragraphs))
    all_items.extend(parse_reviewer6(paragraphs))

    json_path = OUT_DIR / "Paper_ReveiwComments_Parsed_crsr.json"
    json_path.write_text(json.dumps(all_items, indent=2, ensure_ascii=False), encoding="utf-8")

    md_path = OUT_DIR / "Paper_ReveiwComments_Parsed_crsr.md"
    write_markdown(md_path, all_items)

    docx_path = OUT_DIR / "Paper_ReveiwComments_Structured_crsr.docx"
    write_docx(docx_path, all_items)

    manifest_path = OUT_DIR / "Paper_ReveiwComments_Portal_Manifest_crsr.csv"
    with manifest_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["portal_id", "reviewer", "maps_to_response_id", "comment_preview", "author_note_count"])
        writer.writeheader()
        for item in all_items:
            writer.writerow({
                "portal_id": item["id"],
                "reviewer": item["reviewer"],
                "maps_to_response_id": item.get("maps_to_response_id", ""),
                "comment_preview": item["comment"][:200].replace("\n", " "),
                "author_note_count": len(item.get("author_notes", [])),
            })

    by_reviewer = {}
    for item in all_items:
        by_reviewer[item["reviewer"]] = by_reviewer.get(item["reviewer"], 0) + 1
    print(f"Parsed {len(all_items)} items from {len(paragraphs)} paragraphs")
    print("By reviewer:", by_reviewer)
    print("Wrote:", full_txt, json_path, md_path, docx_path, manifest_path)


if __name__ == "__main__":
    main()