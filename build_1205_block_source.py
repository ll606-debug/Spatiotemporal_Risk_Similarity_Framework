"""Build block source for 1205: crsr blue blocks + Major Revision RC1 overlays."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CRSR = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_crsr.tex"
OUT = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_1205_blocks.tex"

BLOCK = re.compile(
    r"(% BEGIN REVEIEW (?P<id>[^\n]+)\n)(?P<body>.*?)(% END REVEIEW (?P=id)\n)",
    re.DOTALL,
)

CLOSE_MARK = r"\noindent *REVEIEW"

OVERLAYS: dict[str, str] = {
    "RESPONSE R1": r"""
\par\noindent\textbf{Major revision (Editor/R1) cross-walk.} Comments~(1)--(12) are addressed explicitly in the blue notes at Equation~(\ref{eq:RiskIndex}) (Comment~1), Phase~5 and Table~\ref{tab:What-If_441165_2} (Comments~2 and~7), Equation~(\ref{eq:SimilarityScore}) and Phase~4 (Comments~3 and~6), data integration (Comment~4), Phase~3 Tables~\ref{tab:phase3_results}--\ref{tab:phase3_results_Act_Pred_441165} (Comment~5), ablation design (Comment~9), intervention tables (Comment~10), subgroup ARI (Comment~11), and reproducibility manifests (Comment~12). All rerunnable checks use the RC1 script suffix and \texttt{review\_results\_RC1/}.
""",
    "RESPONSE R2": r"""
\par\noindent\textbf{Major revision Comment~1 (ARI validity).} Within-year percentile ranks (average ties), $1-\text{percentile}$ for decline/dropout/retention components, and min--max decline scaling are implemented in the inspected Phase~2 code; weights tuned against outcomes that include index components create circularity, not independent validation. \textbf{RC1 evidence:} \texttt{phase2code\_ST\_LLM\_WGHTS\_NODROP\_ARI\_Validation\_ML\_1114\_RC1.py} $\rightarrow$ \texttt{review\_results\_RC1/phase2\_analytics\_ARIVAL\_ML\_RC1.xlsx} (sheets \texttt{ari\_sensitivity\_summary}, \texttt{next\_year\_accuracy}): 2024 holdout Spearman full vs equal-weight ARI $=0.25$; full vs no-dropout/retention $=0.98$; persistence beats ARI regression on next-year dropout/retention MAE.
""",
    "RESPONSE R3": r"""
\par\noindent\textbf{Major revision Comments~3 and~6 (similarity and benchmarking).} Equation~(\ref{eq:SimilarityScore}) is cross-sectional; location is categorical; KNN forecasting neighbours in Phase~3 are not the peer-matching module. \textbf{RC1 evidence:} \texttt{peer\_similarity\_eval\_RC1.py} $\rightarrow$ \texttt{review\_results\_RC1/peer\_similarity\_eval\_RC1.xlsx}: peer score spread and statewide vs top-peer SAT medians for campus 021902003 (2024); does not establish superiority over same-location or statewide baselines without the prespecified peer-forecast benchmark in the draft response.
""",
    "RESPONSE R4A": r"""
\par\noindent\textbf{Major revision Comment~9 (integration ablation).} End-to-end removal of ARI, peer retrieval, What-If, or LLM stages is a prespecified design only; no completed ablation workbook establishes incremental decision quality. Forecast reruns below isolate predictive metrics, not module value.
""",
    "RESPONSE R4B": r"""
\par\noindent\textbf{Major revision Comment~5 (forecast evaluation).} Uniform $\pm20$ accuracy is non-discriminative for ACT; report MAE/RMSE/$R^2$, persistence and campus-mean baselines, and target-specific tolerances with campus-clustered uncertainty. \textbf{RC1 evidence:} \texttt{phase3code\_ST\_LLM\_SIM\_WGHTS\_ST\_RC1.py} $\rightarrow$ \texttt{review\_results\_RC1/phase3\_predictions\_ST\_LLM\_SIM\_WGHTS\_ST\_RC1.xlsx}, sheet \texttt{metrics\_summary} (2023 test; ACT $\pm1$ vs legacy $\pm20$; bootstrap MAE CIs).
""",
    "RESPONSE R5": r"""
\par\noindent\textbf{Major revision Comments~2 and~7 (What-If interpretation).} Scenario inputs are user assumptions; unchanged displayed ARI is a \emph{fixed baseline reference}, not evidence that risk is invariant under improvements. Distinguish arithmetic totals, optional model callbacks, and LLM narratives from causal policy effects. \textbf{RC1 evidence:} \texttt{whatif\_scenario\_ari\_RC1.py} $\rightarrow$ \texttt{review\_results\_RC1/whatif\_scenario\_ari\_RC1.xlsx} (reproduces Table~\ref{tab:What-If_441165_2} assumptions; Phase~4 default scorer mismatch vs Equation~\ref{eq:RiskIndex}).
""",
    "RESPONSE R6": r"""
\par\noindent\textbf{Major revision Comments~8 and~12 (LLM evaluation and transparency).} Tables~14--18 are exploratory; do not support provider rankings without versioned prompts, raw outputs, automated factual checks, and independent expert rubrics with agreement statistics. \textbf{RC1 evidence:} \texttt{llm\_output\_audit\_RC1.py} $\rightarrow$ \texttt{review\_results\_RC1/llm\_output\_audit\_RC1.xlsx}; archive RC1 scripts, workbooks, and this annotated manuscript for replication.
""",
    "FOUR RESPONSE 2": r"""
\par\noindent\textbf{Major revision Comment~4 (dataset and preprocessing).} Report institution counts, campus-year rows, merge rules, missingness, and suppression handling per source field. \textbf{RC1 evidence:} \texttt{data\_panel\_audit\_RC1.py} $\rightarrow$ \texttt{review\_results\_RC1/data\_panel\_audit\_RC1.xlsx} (14{,}301 rows; 1{,}966 campuses; 0 duplicate campus-year keys; annual counts 2016--2024; missingness by variable).
""",
    "FOUR RESPONSE 1": r"""
\par\noindent\textbf{Major revision Comment~11 (subgroup fairness).} Group-level ARI contrasts (e.g., Table~\ref{tab:Group-Level_ARI}) depend on index construction and participation/coverage; they are descriptive, not fairness-certified. Report subgroup sample sizes, missing-data rates, and forecast errors by group where feasible; treat location and socioeconomic proxies as contextual, not causal.
""",
    "THREE RESPONSE 3": r"""
\par\noindent\textbf{Major revision Comment~10 (intervention effectiveness claims).} Numerical readiness or dropout targets in intervention tables are generated illustrations unless traced to observed outcomes or a validated response model; remove or label as hypothetical planning targets only.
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
    text = text.replace("review_results_crsr", "review_results_RC1")
    text = re.sub(r"([a-z0-9_]+)_crsr\.py", r"\1_RC1.py", text, flags=re.I)
    text = re.sub(r"([a-z0-9_]+)_crsr\.xlsx", r"\1_RC1.xlsx", text, flags=re.I)

    def repl(match: re.Match[str]) -> str:
        bid = match.group("id")
        body = match.group("body")
        if bid in OVERLAYS:
            body = inject_overlay(body, OVERLAYS[bid])
        return match.group(1) + body + match.group(4)

    text = BLOCK.sub(repl, text)
    header = "% 1205 block source — CRSR blue responses + Major Revision RC1 overlays (black prose unchanged).\n"
    if not text.startswith("% 1205 block source"):
        text = header + text
    OUT.write_text(text, encoding="utf-8")
    print(f"Wrote {OUT.name} ({len(OVERLAYS)} overlays)")


if __name__ == "__main__":
    main()