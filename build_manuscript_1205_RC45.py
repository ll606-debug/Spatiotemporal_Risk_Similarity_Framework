"""Build Fnl_main_..._1205_RC45.tex (1121 black + RC45 blue only)."""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = Path(__file__).resolve().parent
BASE = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_1121.tex"
SRC = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_1205_RC45_blocks.tex"
OUT = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_1205_RC45.tex"

BLOCK = re.compile(
    r"% BEGIN REVEIEW (?P<id>[^\n]+)\n(?P<body>.*?)% END REVEIEW (?P=id)\n",
    re.DOTALL,
)
SKIP = re.compile(r"ONE PROPOSED|ONE CRSR SUMMARY|ONE METHOD NOTE", re.I)


def strip_blocks(t: str) -> str:
    return BLOCK.sub("", t)


def norm(b: str) -> str:
    b = b.replace("*REVEIEW RESPONSE*", "*REVEIEW ONE RESPONSE *")
    b = b.replace("*REVEIEW ONE RESPONSE*", "*REVEIEW ONE RESPONSE *")
    return re.sub(
        r"(\\noindent )\\textbf\{Reviewer 6 \(ATT-C-(\d+)\):",
        r"\1\\textbf{Reviewer 6 (ATT-C-\2) — ",
        b,
    )


def skip(m: re.Match[str]) -> bool:
    return bool(SKIP.search(m.group("id"))) or "Proposed table note" in m.group("body")


def prefix(source: str, pos: int) -> str:
    parts, last = [], 0
    for m in BLOCK.finditer(source):
        if m.start() >= pos:
            break
        if skip(m):
            last = m.end()
            continue
        parts.append(source[last : m.start()])
        last = m.end()
    parts.append(source[last:pos])
    return "".join(parts)


def line_char(text: str, li: int) -> int:
    if li <= 0:
        return 0
    lines = text.splitlines(keepends=True)
    return sum(len(x) for x in lines[:li]) if li < len(lines) else len(text)


def map_line(cl: int, n: int, ms: list[str], opcodes) -> int:
    if cl <= 0:
        return 0
    if cl >= n:
        return len(ms)
    for tag, i1, i2, j1, j2 in opcodes:
        if i1 <= cl < i2:
            if tag == "equal":
                return j1 + (cl - i1)
            if tag == "delete":
                return j1
            return j1 + round((cl - i1) / max(i2 - i1, 1) * max(j2 - j1, 1))
        if cl == i2:
            return j2
    return len(ms)


def main() -> None:
    if not SRC.exists():
        raise SystemExit("Run build_1205_RC45_block_source.py")
    source = SRC.read_text(encoding="utf-8")
    ms = strip_blocks(BASE.read_text(encoding="utf-8"))
    clines = strip_blocks(source).splitlines()
    mlines = ms.splitlines()
    op = SequenceMatcher(None, clines, mlines, autojunk=False).get_opcodes()
    ins: list[tuple[int, str]] = []
    for m in BLOCK.finditer(source):
        if skip(m):
            continue
        li = map_line(prefix(source, m.start()).count("\n"), len(clines), mlines, op)
        ins.append((line_char(ms, li), norm(m.group(0))))
    ins.sort(key=lambda x: x[0], reverse=True)
    out = ms
    for p, b in ins:
        out = out[:p] + b + out[p:]
    hdr = "% 1205_RC45 — 1121 black prose; Reviewer 4/5 responses in blue (RC45 evidence).\n"
    if not out.startswith("% 1205_RC45"):
        out = hdr + out
    bc = len(re.findall(r"% BEGIN REVEIEW", out))
    if bc != 32 or bc != len(re.findall(r"% END REVEIEW", out)):
        raise SystemExit(f"Block count {bc}")
    if re.search(r"(?m)^.*\S.*% BEGIN REVEIEW", out):
        raise SystemExit("Mid-line block")
    OUT.write_text(out, encoding="utf-8")
    (PKG / OUT.name).write_text(out, encoding="utf-8")
    print("Wrote", OUT.name)


if __name__ == "__main__":
    main()