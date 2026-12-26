"""Build 1205 manuscript: 1121 black prose + 1205_blocks blue inserts only."""
from __future__ import annotations

import re
import shutil
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = Path(__file__).resolve().parent
BASE = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_1121.tex"
SOURCE_BLOCKS = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_1205_blocks.tex"
OUT = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_1205.tex"
OUT_COPY = PKG / "Fnl_main_clean_editable_Springer_ScientificReport_1205.tex"

BLOCK = re.compile(
    r"% BEGIN REVEIEW (?P<id>[^\n]+)\n(?P<body>.*?)% END REVEIEW (?P=id)\n",
    re.DOTALL,
)
SKIP_BLOCK_IDS = re.compile(r"ONE PROPOSED|ONE CRSR SUMMARY|ONE METHOD NOTE", re.I)


def normalize_block(block: str) -> str:
    block = block.replace("*REVEIEW RESPONSE*", "*REVEIEW ONE RESPONSE *")
    block = block.replace("*REVEIEW ONE RESPONSE*", "*REVEIEW ONE RESPONSE *")
    block = re.sub(
        r"(\\noindent )\\textbf\{Reviewer 6 \(ATT-C-(\d+)\):",
        r"\1\\textbf{Reviewer 6 (ATT-C-\2) — ",
        block,
    )
    return block


def strip_review_blocks(text: str) -> str:
    return BLOCK.sub("", text)


def should_skip(match: re.Match[str]) -> bool:
    bid = match.group("id")
    if SKIP_BLOCK_IDS.search(bid):
        return True
    return "Proposed table note" in match.group("body")


def source_black_prefix(source: str, source_pos: int) -> str:
    parts: list[str] = []
    last = 0
    for match in BLOCK.finditer(source):
        if match.start() >= source_pos:
            break
        if should_skip(match):
            last = match.end()
            continue
        parts.append(source[last : match.start()])
        last = match.end()
    parts.append(source[last:source_pos])
    return "".join(parts)


def char_index_for_line(text: str, line_index: int) -> int:
    if line_index <= 0:
        return 0
    lines = text.splitlines(keepends=True)
    if line_index >= len(lines):
        return len(text)
    return sum(len(line) for line in lines[:line_index])


def map_crsr_line_to_ms(
    crsr_line: int,
    crsr_line_count: int,
    ms_lines: list[str],
    opcodes: list[tuple[str, int, int, int, int]],
) -> int:
    if crsr_line <= 0:
        return 0
    if crsr_line >= crsr_line_count:
        return len(ms_lines)
    for tag, i1, i2, j1, j2 in opcodes:
        if i1 <= crsr_line < i2:
            if tag == "equal":
                return j1 + (crsr_line - i1)
            if tag == "delete":
                return j1
            span = max(i2 - i1, 1)
            return j1 + round((crsr_line - i1) / span * max(j2 - j1, 1))
        if crsr_line == i2:
            return j2
    return len(ms_lines)


def collect_insertions(source: str, manuscript: str) -> list[tuple[int, str, str]]:
    crsr_lines = strip_review_blocks(source).splitlines()
    ms_lines = manuscript.splitlines()
    opcodes = SequenceMatcher(None, crsr_lines, ms_lines, autojunk=False).get_opcodes()
    insertions: list[tuple[int, str, str]] = []
    for match in BLOCK.finditer(source):
        if should_skip(match):
            continue
        prefix = source_black_prefix(source, match.start())
        crsr_line = prefix.count("\n")
        ms_line = map_crsr_line_to_ms(crsr_line, len(crsr_lines), ms_lines, opcodes)
        pos = char_index_for_line(manuscript, ms_line)
        insertions.append((pos, match.group("id"), normalize_block(match.group(0))))
    return insertions


def main() -> None:
    block_src = SOURCE_BLOCKS
    if not block_src.exists():
        raise SystemExit("Run build_1205_block_source.py first")
    if not BASE.exists():
        raise SystemExit("Missing 1121 base")
    source = block_src.read_text(encoding="utf-8")
    manuscript = strip_review_blocks(BASE.read_text(encoding="utf-8"))
    insertions = collect_insertions(source, manuscript)
    insertions.sort(key=lambda x: x[0], reverse=True)
    out = manuscript
    for pos, _bid, block in insertions:
        out = out[:pos] + block + out[pos:]
    header = (
        "% 1205 manuscript — black prose from Fnl_main_..._1121.tex; "
        "Major Revision responses in blue only (RC1 evidence paths).\n"
    )
    if not out.startswith("% 1205 manuscript"):
        out = header + out
    begins = len(re.findall(r"% BEGIN REVEIEW", out))
    ends = len(re.findall(r"% END REVEIEW", out))
    if begins != ends or begins != 32:
        raise SystemExit(f"Review block count mismatch: {begins} begins, {ends} ends")
    if re.search(r"(?m)^.*\S.*% BEGIN REVEIEW", out):
        raise SystemExit("Review block inserted mid-line")
    OUT.write_text(out, encoding="utf-8")
    OUT_COPY.write_text(out, encoding="utf-8")
    print(f"Wrote {OUT.name}: {begins} blue blocks")


if __name__ == "__main__":
    main()