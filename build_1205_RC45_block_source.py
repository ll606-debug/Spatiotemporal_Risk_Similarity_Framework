"""Blue block source for 1205_RC45 (Reviewer 4 and 5 evidence overlays)."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CRSR = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_crsr.tex"
OUT = ROOT / "Fnl_main_clean_editable_Springer_ScientificReport_1205_RC45_blocks.tex"
BLOCK = re.compile(
    r"(% BEGIN REVEIEW (?P<id>[^\n]+)\n)(?P<body>.*?)(% END REVEIEW (?P=id)\n)",
    re.DOTALL,
)
CLOSE = r"\noindent *REVEIEW"

OVERLAYS: dict[str, str] = {
    "RESPONSE R1": r"""
\par\noindent\textbf{Reviewer 4/5 (RC45) map.} W1 circular ARI: \texttt{RESPONSE R2}. W2 fixed What-If ARI: \texttt{RESPONSE R5}. W3 similarity unevaluated: \texttt{RESPONSE R3}, \texttt{FOUR RESPONSE 5}. W4 forecasting: \texttt{RESPONSE R4B}, \texttt{FOUR RESPONSE 4}. W5/R5 LLM: \texttt{RESPONSE R6}, \texttt{FOUR RESPONSE 7}. Data/preprocessing: \texttt{FOUR RESPONSE 2}. Eq.~(1): \texttt{FOUR RESPONSE 3}. All evidence: \texttt{review\_results\_RC45/} via \texttt{*\_RC45.py}.
""",
    "RESPONSE R2": r"""
\par\noindent\textbf{R4 W1 / R5 risk-index circularity.} Dropout and retention are index inputs and tuning targets; high Spearman is not independent validation. \textbf{RC45:} \texttt{phase2code\_ST\_LLM\_WGHTS\_NODROP\_ARI\_Validation\_ML\_1114\_RC45.py} $\rightarrow$ \texttt{phase2\_analytics\_ARIVAL\_ML\_RC45.xlsx} (sheets \texttt{ari\_sensitivity\_summary}, \texttt{next\_year\_accuracy}): equal-weight vs full ARI Spearman $\approx 0.25$ on 2024 holdout; persistence MAE beats ARI regression on next-year dropout/retention.
""",
    "RESPONSE R3": r"""
\par\noindent\textbf{R4 W3 (similarity not evaluated).} Equation~(3) is cross-sectional; ``best'' 0.33/0.33/0.34 weights lack a stated criterion. \textbf{RC45:} \texttt{peer\_similarity\_eval\_RC45.py} $\rightarrow$ \texttt{peer\_similarity\_eval\_RC45.xlsx} (score distribution and statewide vs peer SAT medians for one campus-year); head-to-head benchmark superiority is \emph{not} established.
""",
    "RESPONSE R4A": r"""
\par\noindent\textbf{R4 integration.} Six-phase pipeline is a prototype wiring of standard parts; no completed ablation workbook shows incremental decision quality over forecasting-only or template reporting.
""",
    "RESPONSE R4B": r"""
\par\noindent\textbf{R4 W4 / R5 $\pm$20 ACT accuracy.} Add persistence and campus-mean baselines; describe KNN ($k$, features, lags) in one versioned run. \textbf{RC45:} \texttt{phase3code\_ST\_LLM\_SIM\_WGHTS\_ST\_RC45.py} $\rightarrow$ \texttt{phase3\_predictions\_ST\_LLM\_SIM\_WGHTS\_ST\_RC45.xlsx}, sheet \texttt{metrics\_summary}: ACT $\pm 1$ vs legacy $\pm 20$; bootstrap MAE CIs; SAT vs ACT skill differs by target---no general ``similarity model wins'' claim.
""",
    "RESPONSE R5": r"""
\par\noindent\textbf{R4 W2 / R5 What-If ARI held fixed.} Table~\ref{tab:What-If_441165_2} keeps ARI at 40.72 while SAT Math changes; unchanged score is a \emph{fixed baseline reference}, not evidence of persistent subgroup drivers. \textbf{RC45:} \texttt{whatif\_scenario\_ari\_RC45.py} $\rightarrow$ \texttt{whatif\_scenario\_ari\_RC45.xlsx}; Phase~4 default scorer $\neq$ Phase~2 Equation~\ref{eq:RiskIndex}---recalculation is planned, not reported.
""",
    "RESPONSE R6": r"""
\par\noindent\textbf{R4 W5 / R5 LLM evaluation.} Two campus scenarios and Table~16-style scores are exploratory: no reproducible rater protocol, agreement, repeat-run distribution, or non-LLM baseline. Withdraw superiority and 5/5 claims. \textbf{RC45:} \texttt{llm\_output\_audit\_RC45.py} $\rightarrow$ \texttt{llm\_output\_audit\_RC45.xlsx} (factual baseline checks); full multi-provider protocol remains outstanding.
""",
    "FOUR RESPONSE 1": r"""
\par\noindent\textbf{R4 S1/S3.} Institution-level framing and Table~\ref{tab:Group-Level_ARI} heterogeneity are motivating illustrations, not validated benchmarking gains. Complement-only groups (Not Foster Care, etc.) are near All Students and may reflect masking; denominators and suppression must be reported before policy inference.
""",
    "FOUR RESPONSE 2": r"""
\par\noindent\textbf{R4 data/preprocessing.} Reconcile five source families vs Phase~1/Fig.~1 labels; report campus-year counts and missingness after each merge. \textbf{RC45:} \texttt{data\_panel\_audit\_RC45.py} $\rightarrow$ \texttt{data\_panel\_audit\_RC45.xlsx}: 14{,}301 rows, 1{,}966 campuses, annual counts 2016--2024, duplicate keys 0, missingness by variable; repeated SAT pairs in Table~\ref{tab:Sample_Datasetrows} require observed/imputed flags before interpreting forecast skill.
""",
    "FOUR RESPONSE 3": r"""
\par\noindent\textbf{R4 Eq.~(1).} Percentiles are within-year across rows in the inspected Phase~2 code; decline uses a 3-year rolling mean with min--max scaling. Report weight search and sensitivity (equal-weight, no-dropout/retention) on holdout years; treat dropout/retention as external targets when excluded from the index. \textbf{RC45:} \texttt{phase2\_analytics\_ARIVAL\_ML\_RC45.xlsx}; \texttt{risk\_tier\_table5\_audit\_RC45.xlsx} for Table~\ref{tab:Group-Level_ARI} tier mismatches vs stated cutoffs.
""",
    "FOUR RESPONSE 4": r"""
\par\noindent\textbf{R4 Phase 3.} ST script uses train/validation/test years (2021/2022/2023 in CRSR rerun); same campuses can appear across years---state temporal vs campus-disjoint outer CV explicitly. KNN-Jaccard column labels in single-campus tables are not peer-matching. TSI rows in Discussion need matching Table~7 regeneration or caveat.
""",
    "FOUR RESPONSE 5": r"""
\par\noindent\textbf{R4 Phase 4 / Eq.~(3).} Dropout/retention similarity uses percentage-point gaps without bounded normalization in the submitted equation; location is binary same-category. Document one prespecified peer sort (similarity desc, tie-break by campus ID); do not conflate with post-hoc ACT/SAT sorting within the peer list.
""",
    "FOUR RESPONSE 6": r"""
\par\noindent\textbf{R4 Phases 5--6.} Table~\ref{tab:What-If_441165_2} Total SAT delta is arithmetic ($513+516$); TSI unchanged in the displayed row. Tables 12--13 set uniform ACT 25 and halved participation as stress targets unless peer-derived benchmarks are logged separately.
""",
    "FOUR RESPONSE 7": r"""
\par\noindent\textbf{R4 LLM section.} Condense Tables 14--18 in the main text; move full outputs to supplement. Match Evaluation Protocol dimensions to any retained scoring table; quantify repeat runs if consistency is claimed.
""",
    "TWO RESPONSE 1": r"""
\par\noindent\textbf{R4/R5 weight sensitivity.} Development-only retuning required; 2024 records must not tune weights evaluated on the same year without a disjoint partition.
""",
    "TWO RESPONSE 2": r"""
\par\noindent\textbf{R5 What-If internal inconsistency.} Inputs that enter Equation~(1) are changed in scenarios while displayed ARI is fixed---black Discussion must not treat invariance as substantive.
""",
    "TWO RESPONSE 3": r"""
\par\noindent\textbf{R4 retention definition.} Campus\_Retention\_2223 is grade-level (held back); higher rate is adverse; verify field before sign in risk contribution.
""",
    "TWO RESPONSE 4": r"""
\par\noindent\textbf{R4 KNN specification.} Five neighbours, inverse-distance, Euclidean/cosine on lagged standardized features in inspected Phase~3 ST script; align Table~6--7 with one locked run.
""",
    "THREE RESPONSE 1": r"""
\par\noindent\textbf{R5 fixed ARI in What-If.} Same boundary as R4 W2; component recomputation check is illustrative only in CRSR materials.
""",
    "THREE RESPONSE 2": r"""
\par\noindent\textbf{R4/R5 scenario vs policy.} Targets in Tables 12--13 are user assumptions, not causal effects; LLM text narrates inputs.
""",
    "THREE RESPONSE 3": r"""
\par\noindent\textbf{R5 unsupported LLM effect sizes.} Remove or label hypothetical; factual-consistency audit is not domain expert validation.
""",
    "FIVE RESPONSE 3": r"""
\par\noindent\textbf{R4 What-If Table 9.} +20 Math SAT $\Rightarrow$ +20 Total when ERW fixed is deterministic, not an ML forecast; ML re-run on modified inputs is not established in the published table.
""",
}


def inject(body: str, extra: str) -> str:
    if extra.strip() in body:
        return body
    if CLOSE in body:
        h, t = body.rsplit(CLOSE, 1)
        return h + extra + "\n" + CLOSE + t
    return body + extra


def main() -> None:
    text = CRSR.read_text(encoding="utf-8")
    text = text.replace("review_results_crsr", "review_results_RC45")
    text = re.sub(r"([a-z0-9_]+)_crsr\.(py|xlsx)", r"\1_RC45.\2", text, flags=re.I)

    def repl(m: re.Match[str]) -> str:
        body = m.group("body")
        bid = m.group("id")
        if bid in OVERLAYS:
            body = inject(body, OVERLAYS[bid])
        return m.group(1) + body + m.group(4)

    text = BLOCK.sub(repl, text)
    if not text.startswith("% 1205_RC45"):
        text = "% 1205_RC45 block source (Reviewer 4/5 blue overlays only).\n" + text
    OUT.write_text(text, encoding="utf-8")
    print(f"Wrote {OUT.name} ({len(OVERLAYS)} overlays)")


if __name__ == "__main__":
    main()