"""response_to_reviewers_combined_1205_RC5.tex — Reviewer 4 and 5 (from scratch)."""
from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = Path(__file__).resolve().parent
OUT = ROOT / "response_to_reviewers_combined_1205_RC5.tex"
TPL = ROOT / "response_to_reviewers_crsr.tex"

SECTIONS = [
    ("Reviewer 4 — Overall", "Reject, encourage resubmit after core methodological fixes."),
    ("R4 — S1–S3", "Institution-level focus and public longitudinal data are strengths; Table 5 heterogeneity is illustrative."),
    ("R4 — W1", "Circular ARI weighting vs dropout/retention."),
    ("R4 — W2", "Fixed What-If ARI interpreted as substantive."),
    ("R4 — W3", "Similarity benchmarking not evaluated."),
    ("R4 — W4", "Forecasting: baselines, KNN description, metrics."),
    ("R4 — W5", "LLM: two scenarios, no rubric."),
    ("R4 — Data", "Merge counts, repeated SAT values, retention definition, train/test years."),
    ("R4 — Phase 3–6", "KNN, similarity algorithm, What-If arithmetic, LLM tables length."),
    ("Reviewer 5 — Overall", "LLM evaluation not reproducible; What-If/R5 inconsistency; circular ARI."),
]

RESP = {
    "Reviewer 4 — Overall": (
        "We agree that integration alone is insufficient and that the cited defects (circular index, "
        "fixed What-If ARI, unevaluated peers, weak forecast baselines, exploratory LLM tables) must be "
        "resolved or explicitly bounded before resubmission.",
        "Blue map: \\texttt{RESPONSE R1} in \\texttt{Fnl\\_main\\_...\\_1205\\_RC45.tex}.",
    ),
    "R4 — S1–S3": (
        "We retain institution-level motivation without claiming validated decision gains from subgroup tables.",
        "\\texttt{FOUR RESPONSE 1}.",
    ),
    "R4 — W1": (
        "Sensitivity and next-year checks show tuning overlap with index inputs; external outcomes still needed.",
        "\\texttt{phase2\\_analytics\\_ARIVAL\\_ML\\_RC45.xlsx}; \\texttt{RESPONSE R2}.",
    ),
    "R4 — W2": (
        "40.72 is a fixed baseline reference; invariance is not evidence of persistent drivers.",
        "\\texttt{whatif\\_scenario\\_ari\\_RC45.xlsx}; \\texttt{RESPONSE R5}.",
    ),
    "R4 — W3": (
        "Peer similarity workbook documents one campus-year spread; criterion-based superiority not shown.",
        "\\texttt{peer\\_similarity\\_eval\\_RC45.xlsx}; \\texttt{RESPONSE R3}, \\texttt{FOUR RESPONSE 5}.",
    ),
    "R4 — W4": (
        "CRSR rerun adds persistence baseline and scale-aware ACT tolerance; regenerate Tables 6--7 from one run.",
        "\\texttt{phase3\\_predictions\\_ST\\_LLM\\_SIM\\_WGHTS\\_ST\\_RC45.xlsx}; \\texttt{RESPONSE R4B}.",
    ),
    "R4 — W5": (
        "Withdraw Table 16 rankings; archive prompts/configs when available.",
        "\\texttt{llm\\_output\\_audit\\_RC45.xlsx}; \\texttt{RESPONSE R6}.",
    ),
    "R4 — Data": (
        "Panel audit reports row/campus counts and missingness; repeated SAT pairs flagged for verification.",
        "\\texttt{data\\_panel\\_audit\\_RC45.xlsx}; \\texttt{FOUR RESPONSE 2}.",
    ),
    "R4 — Phase 3–6": (
        "KNN settings, peer sort, and scenario arithmetic documented in blue; condense LLM output in main text.",
        "\\texttt{FOUR RESPONSE 4--7}, \\texttt{FIVE RESPONSE 3}.",
    ),
    "Reviewer 5 — Overall": (
        "We agree the issues exceed cosmetic revision: independent ARI validation, reconstructed What-If ARI, "
        "and a reproducible multi-rater LLM protocol are required for causal or superiority claims. RC45 blue text "
        "and workbooks state current evidence limits; black prose unchanged in this build.",
        "Run: \\texttt{python 1205crsr/run\\_analyses\\_RC45.py}.",
    ),
}


def main() -> None:
    pre, _, _ = TPL.read_text(encoding="utf-8").partition(r"\begin{document}")
    parts = [
        pre,
        r"""
\begin{document}
\begin{center}
{\Large\bfseries Response to Reviewers 4 and 5 (RC45 package)}\\[4pt]
{\normalsize Manuscript: institutional analytics + LLM-assisted prototype}\\[4pt]
{\small Annotated MS: \texttt{Fnl\_main\_clean\_editable\_Springer\_ScientificReport\_1205\_RC45.tex}}
\end{center}

\noindent\textbf{Note.} Black manuscript text is unchanged; additions are blue embedded responses citing \texttt{*\_RC45.py} and \texttt{review\_results\_RC45/}.

Dear Editor and Reviewers,

""",
    ]
    for title, comment in SECTIONS:
        parts.append(f"\\reviewcomment{{{title}}}{{{comment}}}\n")
        a, loc = RESP[title]
        parts.append(f"\\answerloc{{{a}}}{{{loc}}}\n")
    parts.append("\\end{document}\n")
    OUT.write_text("".join(parts), encoding="utf-8")
    shutil.copy2(OUT, PKG / OUT.name)
    print("Wrote", OUT.name)


if __name__ == "__main__":
    main()