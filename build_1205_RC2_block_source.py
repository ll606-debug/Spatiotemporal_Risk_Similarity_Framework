"""Block source for 1205_RC2: crsr blue + RC2 reviewer-comment overlays."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CRSR = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_crsr.tex"
OUT = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_1205_RC2_blocks.tex"

BLOCK = re.compile(
    r"(% BEGIN REVEIEW (?P<id>[^\n]+)\n)(?P<body>.*?)(% END REVEIEW (?P=id)\n)",
    re.DOTALL,
)
CLOSE_MARK = r"\noindent *REVEIEW"

OVERLAYS: dict[str, str] = {
    "RESPONSE R1": r"""
\par\noindent\textbf{RC2 reviewer cross-walk (Comments 1--7).} Phase~5 vs Section~5.2 fixed ARI (C1): \texttt{RESPONSE R5}. Scenario vs policy (C2): \texttt{THREE RESPONSE 2}. Quantified interventions and ACT domain check (C3): \texttt{THREE RESPONSE 3}. Table~\ref{tab:Group-Level_ARI} tiers (C4): \texttt{TWO RESPONSE 1}. LLM Tables~16--18 (C5): \texttt{RESPONSE R6}. Agent provenance and ablation (C6): \texttt{RESPONSE R4A} and \texttt{RESPONSE R6}. Code/data release (C7): \texttt{RESPONSE R6} and \texttt{FOUR RESPONSE 2}. Evidence workbooks: \texttt{review\_results\_RC2/}.
""",
    "RESPONSE R2": r"""
\par\noindent\textbf{RC2 Comment~4 (risk-tier consistency).} Manuscript thresholds: high if $>55$, moderate if $48$--$55$, lower if $<48$. \textbf{RC2 evidence:} \texttt{risk\_tier\_table5\_audit\_RC2.py} $\rightarrow$ \texttt{review\_results\_RC2/risk\_tier\_table5\_audit\_RC2.xlsx} (sheet \texttt{mismatches}): e.g.\ All\_Students Rural/Urban ($49.83/50.62$) labeled Tier~1 but rule gives Tier~2; Not\_Dyslexia and Not\_EB\_EL ($48$--$49$) labeled Tier~3 but rule gives Tier~2. Regenerate tier labels from one rule aligned with Section~4.1 before prioritization claims; \texttt{phase2code\_*\_RC2.py} implements the same cutoff function for recomputation checks.
""",
    "RESPONSE R4A": r"""
\par\noindent\textbf{RC2 Comment~6 (incremental value / not validated agents).} Prespecified comparisons: analytics-only pipeline, template/rule reporting, single-LLM call, and full scripted workflow on matched campus tasks; end-to-end ablation remains uncompleted. ``Agent'' denotes staged scripts with optional LLM callbacks, not verified autonomous tool orchestration.
""",
    "RESPONSE R4B": r"""
\par\noindent\textbf{RC2 Comment~6 (numerical provenance).} User targets, deterministic arithmetic, Phase~3 model outputs, and LLM narratives must be labeled separately in tables; validated effect estimates are not produced by the current Phase~4--6 paths.
""",
    "RESPONSE R5": r"""
\par\noindent\textbf{RC2 Comment~1 (What-If risk reconciliation).} Section~4.1 language implying recomputed risk conflicts with Section~5.2 and Table~\ref{tab:What-If_441165_2}, where ARI stays at $40.72$ while Math SAT moves $496\to516$. Unchanged ARI is a \emph{fixed baseline reference} (implementation choice), not proof of persistent structural disparity. \textbf{RC2 evidence:} \texttt{whatif\_scenario\_ari\_RC2.py} $\rightarrow$ \texttt{review\_results\_RC2/whatif\_scenario\_ari\_RC2.xlsx}; scenario recomputation with Phase~2 Equation~\ref{eq:RiskIndex} remains a planned fix, not a reported result.
""",
    "RESPONSE R6": r"""
\par\noindent\textbf{RC2 Comments~5, 6, and~7 (LLM evaluation, agents, reproducibility).} Table~\ref{tab:LLM_Comparison} scores are exploratory; withdraw $5/5$ superiority claims absent versioned prompts, evaluator blinding, agreement, and repeat-run distributions. \textbf{RC2 evidence:} \texttt{llm\_output\_audit\_RC2.py} $\rightarrow$ \texttt{review\_results\_RC2/llm\_output\_audit\_RC2.xlsx}. Planned public repository: preprocessing, ARI, forecasting, What-If, LLM prompts/configs, and \texttt{*\_RC2.py} with dependency pins; processed student data released only under institutional agreements (synthetic/public-source rebuild instructions otherwise).
""",
    "THREE RESPONSE 1": r"""
\par\noindent\textbf{RC2 Comment~1 (withdraw invariance conclusions).} Do not infer persistent subgroup disparity or index validity from a held-fixed ARI in What-If tables; black-text Discussion claims citing invariance should be read against this fixed-reference implementation.
""",
    "THREE RESPONSE 2": r"""
\par\noindent\textbf{RC2 Comment~2 (targets vs policy effects).} Tables~\ref{tab:Model_INPUT_ScenarioONE}--\ref{tab:Model_INPUT_ScenarioTWO} set ACT/SAT targets and participation assumptions---target-based scenario exploration, not estimated policy impacts. Abstract/Sections~6--7 must match the Section~5.2 boundary statement before the LLM Evaluation Protocol.
""",
    "THREE RESPONSE 3": r"""
\par\noindent\textbf{RC2 Comment~3 (unsupported quantified effects).} Readiness gains ($10$--$15$~pp), risk-category deltas ($0.1$--$0.2$), and Fig.~7 ``$10$-point ARI reduction'' are unvalidated LLM illustrations unless traced to data or a calibration model. Table~\ref{tab:WhatIf_Group_level} ``perfect $25.00$'' is an ACT domain error (max $36$; $25$ is a scenario target). \textbf{RC2 evidence:} \texttt{llm\_output\_audit\_RC2.py} flags baseline/scenario numeric mismatches; label or remove unsupported numbers before policy use.
""",
    "TWO RESPONSE 1": r"""
\par\noindent\textbf{RC2 Comment~4 (Table~\ref{tab:Group-Level_ARI}).} See \texttt{risk\_tier\_table5\_audit\_RC2.xlsx}; interpretation column ``High/Lower'' must follow the same thresholds as the Tier column after regeneration.
""",
    "FIVE RESPONSE 3": r"""
\par\noindent\textbf{RC2 Comments~1--2.} Reconcile Phase~5 method text with fixed baseline ARI; scenario tables document assumptions and derived sums, not causal readiness or equity outcomes.
""",
    "FOUR RESPONSE 6": r"""
\par\noindent\textbf{RC2 Comment~2.} Log scenario inputs, deterministic derivations, and any optional prediction callbacks separately; LLM text does not validate policy effects.
""",
    "FOUR RESPONSE 2": r"""
\par\noindent\textbf{RC2 Comment~7 (reproducibility).} \texttt{data\_panel\_audit\_RC2.py} and companion \texttt{*\_RC2.py} scripts document merge counts; archive prompts and model configs alongside \texttt{review\_results\_RC2/} for independent reruns.
""",
}


def inject_overlay(body: str, overlay: str) -> str:
    if overlay.strip() in body:
        return body
    if CLOSE_MARK in body:
        head, tail = body.rsplit(CLOSE_MARK, 1)
        return head + overlay + "\n" + CLOSE_MARK + tail
    return body + overlay


def main() -> None:
    text = CRSR.read_text(encoding="utf-8")
    text = text.replace("review_results_crsr", "review_results_RC2")
    text = re.sub(r"([a-z0-9_]+)_crsr\.py", r"\1_RC2.py", text, flags=re.I)
    text = re.sub(r"([a-z0-9_]+)_crsr\.xlsx", r"\1_RC2.xlsx", text, flags=re.I)

    def repl(match: re.Match[str]) -> str:
        bid = match.group("id")
        body = match.group("body")
        if bid in OVERLAYS:
            body = inject_overlay(body, OVERLAYS[bid])
        return match.group(1) + body + match.group(4)

    text = BLOCK.sub(repl, text)
    header = "% 1205_RC2 block source — blue only overlays for Comments 1--7.\n"
    if not text.startswith("% 1205_RC2"):
        text = header + text
    OUT.write_text(text, encoding="utf-8")
    print(f"Wrote {OUT.name} ({len(OVERLAYS)} overlays)")


if __name__ == "__main__":
    main()