"""Build response_to_reviewers_combined_1205_RC2.tex (7 RC2 comments + manuscript locators)."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = Path(__file__).resolve().parent
MANUSCRIPT = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_1205_RC2.tex"
OUTPUT = ROOT / "response_to_reviewers_combined_1205_RC2.tex"
OUTPUT_COPY = PKG / "response_to_reviewers_combined_1205_RC2.tex"
TEMPLATE = ROOT / "response_to_reviewers_crsr.tex"

COMMENTS = (
    (
        "Overall assessment",
        "The manuscript reflects substantial effort in integrating educational data and developing "
        "a system prototype. Nevertheless, important issues remain in risk-index handling, the "
        "distinction between target scenarios and policy effects, the basis for intervention-effect "
        "claims, risk classification, and LLM/agent evaluation.",
    ),
    (
        "Comment 1",
        "Section 4.1 states that the system recomputes risk scores, whereas Section 5.2 says the "
        "Risk Index remains unchanged under the predicted scenario (Table 9; ARI 40.72 while SAT "
        "Math increases). Please reconcile implementation with methods and label fixed baseline "
        "vs scenario-dependent ARI.",
    ),
    (
        "Comment 2",
        "Tables 12--13 set scenario targets; Tables 14--15 interpret them as policy improvements. "
        "Distinguish user targets, predictions, and causal effects; narrow Abstract and Sections 6--7.",
    ),
    (
        "Comment 3",
        "Tables 10--11 and Figure 7 give quantified intervention effects without calibration; "
        "Table 8 ``perfect 25.00'' ACT error (max 36). Remove or label unsupported numbers.",
    ),
    (
        "Comment 4",
        "Table 5 tier labels conflict with stated thresholds (>55, 48--55, <48) for All Students, "
        "Not Dyslexia, Not EB EL, and others.",
    ),
    (
        "Comment 5",
        "Table 16 ranks LLMs (ChatGPT 5/5) without full protocol, blinding, agreement, or repeats.",
    ),
    (
        "Comment 6",
        "Agent claims exceed evidence; clarify provenance, tools, failure handling, and incremental "
        "value vs non-LLM pipelines.",
    ),
    (
        "Comment 7",
        "Provide public code repository, prompts, configs, and data-sharing or reconstruction path.",
    ),
)

RESPONSES = {
    "Overall assessment": (
        "We agree that credibility requires reconciling What-If risk display with methods text, "
        "narrowing policy-effect language, fixing tier logic, and replacing exploratory LLM tables "
        "with a documented protocol. Blue notes in "
        "\\texttt{Fnl\\_main\\_...\\_1205\\_RC2.tex} cite \\texttt{*\\_RC2.py} outputs in "
        "\\texttt{review\\_results\\_RC2/}; black prose is unchanged pending your full revision pass.",
        "Manuscript blue: \\texttt{RESPONSE R1} cross-walk.",
    ),
    "Comment 1": (
        "We treat unchanged 40.72 as a fixed baseline reference, not evidence of persistent "
        "disparity. \\textbf{Evidence:} \\texttt{whatif\\_scenario\\_ari\\_RC2.py} "
        "$\\rightarrow$ \\texttt{whatif\\_scenario\\_ari\\_RC2.xlsx}. Scenario recomputation "
        "with Equation~(1) is planned, not reported.",
        "Manuscript blue: \\texttt{RESPONSE R5}, \\texttt{THREE RESPONSE 1}, \\texttt{FIVE RESPONSE 3}.",
    ),
    "Comment 2": (
        "Scenario inputs are targets for exploration, not validated policy effects. We will align "
        "Abstract and Discussion with Section~5.2.",
        "Manuscript blue: \\texttt{THREE RESPONSE 2}, \\texttt{FOUR RESPONSE 6}.",
    ),
    "Comment 3": (
        "Quantified readiness/ARI deltas are illustrative unless traced to data; ACT ``perfect 25'' "
        "is a domain error.",
        "Manuscript blue: \\texttt{THREE RESPONSE 3}. \\textbf{Evidence:} "
        "\\texttt{llm\\_output\\_audit\\_RC2.xlsx}.",
    ),
    "Comment 4": (
        "Threshold rule Tier1 if $>55$, Tier2 if $48\\le$ score $\\le 55$, Tier3 if $<48$.",
        "Manuscript blue: \\texttt{RESPONSE R2}, \\texttt{TWO RESPONSE 1}. "
        "\\textbf{Evidence:} \\texttt{risk\\_tier\\_table5\\_audit\\_RC2.xlsx} (sheet \\texttt{mismatches}).",
    ),
    "Comment 5": (
        "Withdraw general LLM rankings; report versioned configs, prompts, repeats, and expert "
        "rubric when available.",
        "Manuscript blue: \\texttt{RESPONSE R6}. \\textbf{Evidence:} "
        "\\texttt{llm\\_output\\_audit\\_RC2.xlsx}.",
    ),
    "Comment 6": (
        "``Agent'' denotes staged analytics with optional LLM steps, not validated autonomous "
        "orchestration. Prespecified ablation vs template/single-LLM baselines is design-only.",
        "Manuscript blue: \\texttt{RESPONSE R4A}, \\texttt{RESPONSE R4B}, \\texttt{RESPONSE R6}.",
    ),
    "Comment 7": (
        "We will publish \\texttt{*\\_RC2.py}, dependency pins, prompts, and reconstruction "
        "instructions; student-level releases follow institutional policy.",
        "Manuscript blue: \\texttt{RESPONSE R6}, \\texttt{FOUR RESPONSE 2}. "
        "\\textbf{Evidence:} \\texttt{data\\_panel\\_audit\\_RC2.xlsx}.",
    ),
}


def load_note_lines() -> dict[str, str]:
    if not MANUSCRIPT.exists():
        return {}
    text = MANUSCRIPT.read_text(encoding="utf-8")
    pattern = re.compile(
        r"% BEGIN REVEIEW (RESPONSE R\w+|\w+ RESPONSE \d+)\n.*?"
        r"% END REVEIEW \1",
        re.DOTALL,
    )
    locs: dict[str, str] = {}
    for m in pattern.finditer(text):
        line = text.count("\n", 0, m.start()) + 1
        locs[m.group(1)] = f"Annotated manuscript ~line {line}"
    return locs


def main() -> None:
    if not MANUSCRIPT.exists():
        raise SystemExit("Run build_manuscript_1205_RC2.py first")
    preamble, _, _ = TEMPLATE.read_text(encoding="utf-8").partition(r"\begin{document}")
    locs = load_note_lines()
    parts = [
        preamble,
        r"""
\begin{document}
\begin{center}
{\Large\bfseries Response to Reviewers --- RC2 package (Comments 1--7)}\\[5pt]
{\normalsize A Spatiotemporal Risk Similarity Framework with LLM-Driven Agents for Educational Decision Support}\\[5pt]
{\small Manuscript file: \texttt{Fnl\_main\_clean\_editable\_Springer\_ScientificReport\_1205\_RC2.tex}}
\end{center}

\noindent\textbf{Author working note.} Black manuscript prose is unchanged in the RC2 build; new material appears only in blue embedded responses. Reproduce evidence with \texttt{python 1205crsr/run\_analyses\_RC2.py}.

Dear Editor and Reviewer,

Thank you for the detailed comments. We respond point by point below.

""",
    ]
    for title, comment in COMMENTS:
        parts.append(f"\\reviewcomment{{{title}}}{{{comment}}}\n")
        resp = RESPONSES[title]
        if isinstance(resp, tuple) and len(resp) == 2:
            body, loc = resp
        else:
            body, loc = resp, ""
        parts.append(f"\\answerloc{{{body}}}{{{loc}}}\n")

    parts.append("\\end{document}\n")
    OUTPUT.write_text("".join(parts), encoding="utf-8")
    shutil.copy2(OUTPUT, OUTPUT_COPY)
    print(f"Wrote {OUTPUT.name} ({len(COMMENTS)} items)")


if __name__ == "__main__":
    main()