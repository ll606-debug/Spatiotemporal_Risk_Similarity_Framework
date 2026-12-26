"""Build 1204 manuscript from 1121 black prose + CRSR blue-only inserts (no black text edits)."""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_1121.tex"
SOURCE_BLOCKS = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_crsr.tex"
OUT = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_1204.tex"
OUT_COPY = Path(__file__).resolve().parent / "Fnl_main_clean_editable_Springer_ScientificReport_1204.tex"

BLOCK = re.compile(
    r"% BEGIN REVEIEW (?P<id>[^\n]+)\n(?P<body>.*?)% END REVEIEW (?P=id)\n",
    re.DOTALL,
)

SKIP_BLOCK_IDS = re.compile(
    r"ONE PROPOSED|ONE CRSR SUMMARY|ONE METHOD NOTE",
    re.I,
)


def normalize_block(block: str) -> str:
    block = block.replace("*REVEIEW RESPONSE*", "*REVEIEW ONE RESPONSE *")
    block = block.replace("*REVEIEW ONE RESPONSE*", "*REVEIEW ONE RESPONSE *")
    block = block.replace(
        r"\noindent \textbf{Reviewer 6 (ATT-C-",
        r"\noindent \textbf{Reviewer 6 (ATT-C-",
    )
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
    crsr_lines: list[str],
    ms_lines: list[str],
    opcodes: list[tuple[str, int, int, int, int]],
) -> int:
    if crsr_line <= 0:
        return 0
    if crsr_line >= len(crsr_lines):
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
        bid = match.group("id")
        block = normalize_block(match.group(0))
        prefix = source_black_prefix(source, match.start())
        crsr_line = prefix.count("\n")
        ms_line = map_crsr_line_to_ms(crsr_line, crsr_lines, ms_lines, opcodes)
        pos = char_index_for_line(manuscript, ms_line)
        insertions.append((pos, bid, block))
    return insertions


def main() -> None:
    if not BASE.exists() or not SOURCE_BLOCKS.exists():
        raise SystemExit("Missing 1121 base or crsr block source")
    source = SOURCE_BLOCKS.read_text(encoding="utf-8")
    manuscript = strip_review_blocks(BASE.read_text(encoding="utf-8"))
    insertions = collect_insertions(source, manuscript)
    insertions.sort(key=lambda x: x[0], reverse=True)

    out = manuscript
    for pos, bid, block in insertions:
        out = out[:pos] + block + out[pos:]

    header = (
        "% 1204 manuscript — black prose copied from Fnl_main_..._1121.tex; "
        "review responses inserted only as blue blocks.\n"
    )
    if not out.startswith("% 1204 manuscript"):
        out = header + out

    begins = len(re.findall(r"% BEGIN REVEIEW", out))
    ends = len(re.findall(r"% END REVEIEW", out))
    if begins != ends:
        raise SystemExit(f"Unbalanced review blocks: {begins} BEGIN vs {ends} END")
    if begins != 32:
        raise SystemExit(f"Expected 32 review blocks; found {begins}")
    inline = re.search(r"(?m)^.*\S.*% BEGIN REVEIEW", out)
    if inline:
        raise SystemExit("A review block was inserted mid-line (broken LaTeX).")

    OUT.write_text(out, encoding="utf-8")
    OUT_COPY.write_text(out, encoding="utf-8")
    print(f"Wrote {OUT.name}: {begins} blue blocks (1121 black prose unchanged)")


if __name__ == "__main__":
    main()