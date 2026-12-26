"""
Batch What-If Agent (v2, with intervention validation)
======================================================
Copy of batch_whatif_agent_similarity_scores.py. Differences from the original:

  * Interventions are diagnosed from the group-average BASELINE plus the gap to the
    best-observed targets, not from the post-target scenario row (which made almost
    every problem disappear).
  * The model must answer with fixed problem codes tied to explicit threshold rules,
    so every recommendation can be checked automatically.
  * Each group gets validation.json: diagnostic precision/recall against the rules,
    grounding checks (schema, cited baseline values, hallucinated codes) and an
    effect-size plausibility check against observed one-year changes in the data.
  * Campus_Retention_2223 is treated as lower-is-better (see LOWER_IS_BETTER).
  * API keys come only from environment variables.

Output structure
----------------
    Batch_results_similarity_Gemini_v2/
      batch_index.json, batch_summary.csv, validation_summary.csv
      CampusType_<code>_Year_<year>/
        summary.json, baseline_metrics.csv, comparison.csv, targets.csv,
        per_campus.csv, narrative.txt, interventions.json, validation.json,
        risk_tile.png, group_comparison.png

Usage
-----
    $env:GEMINI_API_KEY = Read-Host "Gemini API key"
    python batch_whatif_agent_similarity_scores_v2.py
    python batch_whatif_agent_similarity_scores_v2.py --types 11 12 --years 2023
    python batch_whatif_agent_similarity_scores_v2.py --resume
"""

import os
import sys
import json
import argparse
import re
import traceback
import time
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass
from typing import Callable

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")  # non-interactive backend
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

PROJECT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_DIR))

from phase4code_ST_LLM_ALL import (
    WhatIfAgent,
    LLMClient,
    ScenarioConfig,
    ScenarioChange,
)

# ---------------------------------------------------------------------------
# Risk-score visual helpers
# ---------------------------------------------------------------------------
RISK_BANDS = [
    (0,  20, "Excellent readiness", "#2ECC71"),
    (20, 40, "Caution",             "#F1C40F"),
    (40, 60, "Moderate risk",       "#E67E22"),
    (60, 80, "High risk",           "#D35400"),
    (80, 100, "Severe risk",        "#C0392B"),
]


def band_color(score):
    for lo, hi, _, color in RISK_BANDS:
        if lo <= score < hi:
            return color
    return RISK_BANDS[-1][3]


def band_label(score):
    for lo, hi, label, _ in RISK_BANDS:
        if lo <= score < hi:
            return label
    return RISK_BANDS[-1][2]


def find_first(cols, pats):
    for pat in pats:
        for c in cols:
            if pat in c.lower():
                return c
    return None


def _num(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if np.isfinite(number) else None


# ---------------------------------------------------------------------------
# Targets
# ---------------------------------------------------------------------------
HIGHER_IS_BETTER = (
    "English_ACT", "Math_ACT", "Reading_ACT", "Science_ACT", "Compos_ACT",
    "Part_Rate_ACT", "Above_Crit_Rate_ACT", "Above_TSI_Both_Rate_ACT",
    "ERW_SAT", "Math_SAT", "Total_SAT", "Part_Rate_SAT",
    "Above_Crit_Rate_SAT", "Above_TSI_Both_Rate_SAT", "Part_Rate",
)
# Retention is treated as a rate of students held back (a bad outcome), matching the
# original intervention prompt; confirm this against the data dictionary.
LOWER_IS_BETTER = ("Max_Equity_Gap", "Campus_Dropout_2223", "Campus_Retention_2223")


def best_group_targets(group):
    """Return best observed values for supported metrics in one group and year."""
    targets = {}
    for metric in HIGHER_IS_BETTER + LOWER_IS_BETTER:
        if metric not in group.columns:
            continue
        if metric == "Total_SAT" and {"ERW_SAT", "Math_SAT"}.issubset(group.columns):
            continue
        values = pd.to_numeric(group[metric], errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
        if not values.empty:
            targets[metric] = float(values.min() if metric in LOWER_IS_BETTER else values.max())
    return targets


@dataclass(frozen=True)
class TargetMode:
    """How scenario targets are chosen and how they are described to the LLM."""
    name: str
    target_fn: Callable
    benchmark_label: str
    benchmark_header: str
    scenario_note: str
    strategy: str


BEST_OBSERVED = TargetMode(
    name="best_observed",
    target_fn=best_group_targets,
    benchmark_label="best observed",
    benchmark_header="Best observed benchmark per metric in this group (each may come from a different campus)",
    scenario_note="independent best observed metric targets; they may come from different campuses",
    strategy="Independent best observed values within this campus type and year",
)


# ---------------------------------------------------------------------------
# Problem rules (the oracle used to validate recommendations)
# ---------------------------------------------------------------------------
PROBLEM_RULES = {
    "LOW_TSI_SAT": ("Above_TSI_Both_Rate_SAT", "<", 50.0),
    "LOW_TSI_ACT": ("Above_TSI_Both_Rate_ACT", "<", 50.0),
    "LOW_PART_SAT": ("Part_Rate_SAT", "<", 50.0),
    "LOW_PART_ACT": ("Part_Rate_ACT", "<", 50.0),
    "LARGE_EQUITY_GAP": ("Max_Equity_Gap", ">", 10.0),
    "HIGH_DROPOUT": ("Campus_Dropout_2223", ">", 2.0),
    "HIGH_RETENTION_RATE": ("Campus_Retention_2223", ">", 2.0),
}
REQUIRED_FIELDS = ("problem_code", "baseline_value", "intervention", "expected_change", "effect")


def evaluable_rules(baseline):
    """Rules whose metric has a finite value in the baseline."""
    return {code: rule for code, rule in PROBLEM_RULES.items() if _num(baseline.get(rule[0])) is not None}


def detect_problems(baseline):
    """Problem codes whose threshold rule is true for the baseline, with the metric value."""
    fired = {}
    for code, (metric, op, threshold) in evaluable_rules(baseline).items():
        value = _num(baseline.get(metric))
        if (op == "<" and value < threshold) or (op == ">" and value > threshold):
            fired[code] = value
    return fired


# ---------------------------------------------------------------------------
# Intervention agent (baseline-based prompt)
# ---------------------------------------------------------------------------
def build_intervention_prompt(baseline, targets, type_label, year, n_campuses, mode=None):
    mode = mode or BEST_OBSERVED
    evaluable = evaluable_rules(baseline)
    metrics = sorted({rule[0] for rule in evaluable.values()})
    baseline_lines = "\n".join(f"- {m}: {_num(baseline.get(m)):.2f}" for m in metrics) or "- (none)"
    gap_lines = []
    for metric, target in targets.items():
        base = _num(baseline.get(metric))
        if base is not None:
            gap_lines.append(f"- {metric}: baseline {base:.2f} -> {mode.benchmark_label} {target:.2f} (gap {target - base:+.2f})")
    rule_lines = "\n".join(
        f"- {code}: {metric} {op} {threshold:g}" for code, (metric, op, threshold) in evaluable.items()
    ) or "- (none)"
    missing = sorted(code for code in PROBLEM_RULES if code not in evaluable)
    missing_note = f"\nNo data for these problem codes, never report them: {', '.join(missing)}." if missing else ""
    return f"""
You advise a school district. Diagnose problems from the GROUP-AVERAGE BASELINE below, not from the benchmarks.

Group: Campus Type {type_label}, Year {year}, {n_campuses} campuses.

Baseline metrics (group average):
{baseline_lines}

{mode.benchmark_header}:
{chr(10).join(gap_lines) or "- (none)"}

Problem codes and trigger rules. Report a problem only if its rule is true for the baseline:
{rule_lines}{missing_note}

Return ONLY a JSON object, no markdown, in exactly this shape:
{{"recommendations": [{{"problem_code": "<one code above>", "baseline_value": <number copied from the baseline>, "intervention": "<one sentence>", "expected_change": <signed number in the metric's own units achievable within one academic year>, "effect": "<one sentence>"}}], "summary_for_leaders": "<one sentence>"}}
Give one recommendation per triggered problem. If no rule is triggered, return an empty list.
""".strip()


class BaselineInterventionAgent:
    def __init__(self, llm_client):
        self.llm = llm_client

    def recommend(self, baseline, targets, type_label, year, n_campuses, mode=None):
        if self.llm is None:
            raise RuntimeError("No LLM client configured for interventions")
        return self.llm.generate(build_intervention_prompt(baseline, targets, type_label, year, n_campuses, mode))


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
def parse_recommendations(raw):
    """Return (parsed_dict, error). Tolerates markdown fences and surrounding prose."""
    if isinstance(raw, dict):
        return raw, None
    if not isinstance(raw, str) or not raw.strip():
        return None, "empty response"
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw.strip())
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None, "no JSON object found"
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError as exc:
        return None, f"invalid JSON: {exc.msg}"
    return (data, None) if isinstance(data, dict) else (None, "JSON root is not an object")


def build_change_reference(df, campus_col, year_col, min_samples=30):
    """90th percentile of one-year improvements per rule metric, from consecutive-year campus data."""
    metrics = sorted({rule[0] for rule in PROBLEM_RULES.values() if rule[0] in df.columns})
    if not metrics:
        return {}
    panel = df[[campus_col, year_col] + metrics].copy()
    panel[year_col] = pd.to_numeric(panel[year_col], errors="coerce")
    for metric in metrics:
        panel[metric] = pd.to_numeric(panel[metric], errors="coerce").replace([np.inf, -np.inf], np.nan)
    panel = panel.groupby([campus_col, year_col], as_index=False)[metrics].mean().sort_values([campus_col, year_col])
    consecutive = panel.groupby(campus_col)[year_col].diff() == 1
    reference = {}
    for metric in metrics:
        lower_better = any(rule[0] == metric and rule[1] == ">" for rule in PROBLEM_RULES.values())
        change = panel.groupby(campus_col)[metric].diff()[consecutive].dropna()
        improvement = -change if lower_better else change
        improvement = improvement[improvement > 0]
        if len(improvement) >= min_samples:
            reference[metric] = float(improvement.quantile(0.9))
    return reference


def validate_recommendations(parsed, parse_error, baseline, change_reference):
    """Check one group's recommendations against the rules, the baseline data and observed change sizes."""
    oracle = detect_problems(baseline)
    evaluable = evaluable_rules(baseline)
    result = {
        "parse_ok": parsed is not None,
        "parse_error": parse_error,
        "schema_ok": False,
        "oracle_problems": sorted(oracle),
        "predicted_problems": [],
        "true_positives": [],
        "false_positives": [],
        "false_negatives": sorted(oracle),
        "unknown_or_ungrounded_codes": [],
        "value_mismatches": [],
        "wrong_direction": [],
        "implausible_effects": [],
        "unchecked_effects": [],
        "precision": None,
        "recall": None,
    }
    if parsed is None:
        return result
    recs = parsed.get("recommendations")
    if not isinstance(recs, list) or not all(isinstance(r, dict) for r in recs):
        result["parse_error"] = "recommendations is not a list of objects"
        return result

    schema_ok = True
    predicted = []
    for rec in recs:
        if any(field not in rec for field in REQUIRED_FIELDS):
            schema_ok = False
        code = rec.get("problem_code")
        if not (isinstance(code, str) and code in evaluable):
            result["unknown_or_ungrounded_codes"].append(str(code))
            continue
        if code in predicted:
            continue
        predicted.append(code)
        metric, op, _ = PROBLEM_RULES[code]
        actual = _num(baseline.get(metric))
        claimed = _num(rec.get("baseline_value"))
        if claimed is None or abs(claimed - actual) > max(0.5, 0.02 * abs(actual)):
            result["value_mismatches"].append(code)
        change = _num(rec.get("expected_change"))
        if change is None:
            result["unchecked_effects"].append(code)
            continue
        if (change >= 0) if op == ">" else (change <= 0):
            result["wrong_direction"].append(code)
            continue
        limit = change_reference.get(metric)
        if limit is None:
            result["unchecked_effects"].append(code)
        elif abs(change) > limit:
            result["implausible_effects"].append(
                {"code": code, "claimed": change, "p90_one_year_improvement": round(limit, 2)}
            )

    hits = sorted(set(predicted) & set(oracle))
    extras = sorted(set(predicted) - set(oracle))
    misses = sorted(set(oracle) - set(predicted))
    claimed_total = len(predicted) + len(result["unknown_or_ungrounded_codes"])
    result.update({
        "schema_ok": schema_ok,
        "predicted_problems": sorted(predicted),
        "true_positives": hits,
        "false_positives": extras,
        "false_negatives": misses,
        "precision": len(hits) / claimed_total if claimed_total else None,
        "recall": len(hits) / len(oracle) if oracle else None,
    })
    return result


def aggregate_validation(validations):
    """Roll per-group validations up into batch-level metrics."""
    n = len(validations)
    tp = sum(len(v["true_positives"]) for v in validations)
    fp = sum(len(v["false_positives"]) + len(v["unknown_or_ungrounded_codes"]) for v in validations)
    fn = sum(len(v["false_negatives"]) for v in validations)
    by_problem = {}
    for v in validations:
        for code in v["oracle_problems"]:
            entry = by_problem.setdefault(code, {"expected": 0, "found": 0})
            entry["expected"] += 1
            entry["found"] += code in v["true_positives"]
    return {
        "groups": n,
        "parse_ok_rate": sum(v["parse_ok"] for v in validations) / n if n else None,
        "schema_ok_rate": sum(v["schema_ok"] for v in validations) / n if n else None,
        "micro_precision": tp / (tp + fp) if tp + fp else None,
        "micro_recall": tp / (tp + fn) if tp + fn else None,
        "hallucinated_codes": sum(len(v["unknown_or_ungrounded_codes"]) for v in validations),
        "value_mismatches": sum(len(v["value_mismatches"]) for v in validations),
        "wrong_direction": sum(len(v["wrong_direction"]) for v in validations),
        "implausible_effects": sum(len(v["implausible_effects"]) for v in validations),
        "unchecked_effects": sum(len(v["unchecked_effects"]) for v in validations),
        "by_problem": by_problem,
    }


# ---------------------------------------------------------------------------
# LLM provider factory
# ---------------------------------------------------------------------------
def build_llm_providers(selected_provider=None, gemini_model="gemini-3.5-flash-lite"):
    """Return dict name -> client for every available LLM provider."""
    providers = {}

    try:
        api_key = os.getenv("GEMINI_API_KEY")
        if api_key:
            client = LLMClient(
                api_key=api_key,
                model=gemini_model,
                max_output_tokens=16000,  # Gemini reasoning tokens count against this limit.
            )
            if getattr(client, "client", None):
                providers["Gemini"] = client
    except Exception:
        pass

    if selected_provider == "Gemini":
        return providers

    try:
        from phase4code_ST_LLM import (
            OpenAILLMClient, ClaudeLLMClient, AzureOpenAIClient,
            GroqLLMClient, MockLLMClient, OllamaLLMClient,
        )
        for name, factory in (
            ("ChatGPT", OpenAILLMClient),
            ("Claude", ClaudeLLMClient),
            ("MS Copilot", AzureOpenAIClient),
        ):
            try:
                c = factory()
                if getattr(c, "client", None):
                    providers[name] = c
            except Exception:
                pass
        try:
            groq_key = os.getenv("GROQ_API_KEY")
            if groq_key:
                c = GroqLLMClient(api_key=groq_key)
                if getattr(c, "client", None):
                    providers["Groq"] = c
        except Exception:
            pass
        try:
            c = OllamaLLMClient(model="gemma3")
            if getattr(c, "session", None):
                providers["Ollama (gemma3)"] = c
        except Exception:
            pass
        try:
            providers["Mock"] = MockLLMClient()
        except Exception:
            pass
    except Exception:
        pass

    return providers


class StrictGeminiClient:
    MIN_INTERVAL = 5  # seconds between requests, to stay under free-tier per-minute limits
    BACKOFF = (10, 30, 60, 90, 120)

    def __init__(self, client):
        self.client = client
        self.error = None
        self._last_call = 0.0

    def generate(self, prompt):
        self.error = None
        last_error = None
        for attempt in range(len(self.BACKOFF) + 1):
            wait = self.MIN_INTERVAL - (time.monotonic() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            self._last_call = time.monotonic()
            try:
                response = self.client.generate(prompt)
                if not isinstance(response, str) or not response.strip() or response.startswith((
                    "[LLMClient]", "LLM provider not configured or unavailable."
                )):
                    raise RuntimeError("Gemini returned no usable response")
                return response
            except Exception as exc:
                last_error = exc
                if attempt < len(self.BACKOFF):
                    time.sleep(self.BACKOFF[attempt])
        self.error = "Gemini request failed after retries; check credentials, model availability, and quota."
        raise RuntimeError(self.error) from last_error


# ---------------------------------------------------------------------------
# Chart helpers
# ---------------------------------------------------------------------------
def save_risk_tile(risk_score, label_text, out_path):
    fig, ax = plt.subplots(figsize=(5, 1.8))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    rect = mpatches.FancyBboxPatch(
        (0.02, 0.05), 0.96, 0.9,
        boxstyle="round,pad=0.05", facecolor=band_color(risk_score),
        edgecolor="white", linewidth=2,
    )
    ax.add_patch(rect)
    ax.text(0.5, 0.6, label_text, ha="center", va="center",
            fontsize=13, fontweight="bold", color="white")
    ax.text(0.5, 0.3, f"Risk: {risk_score:.1f} - {band_label(risk_score)}",
            ha="center", va="center", fontsize=11, color="white")
    fig.savefig(out_path, bbox_inches="tight", dpi=120)
    plt.close(fig)


def save_group_bar_chart(per_campus_df, campus_col, metrics, title, out_path):
    plot_metrics = [m for m in metrics if m in per_campus_df.columns]
    if not plot_metrics or per_campus_df.empty:
        return
    melted = per_campus_df[[campus_col] + plot_metrics].melt(
        id_vars=campus_col, var_name="Metric", value_name="Value"
    )
    campuses = melted[campus_col].unique()
    n_campus = len(campuses)
    fig_w = min(24, max(8, n_campus * 0.6))
    fig, ax = plt.subplots(figsize=(fig_w, 5))
    n_metrics = len(plot_metrics)
    x = np.arange(n_campus)
    width = 0.8 / n_metrics
    for i, metric in enumerate(plot_metrics):
        vals = []
        for c in campuses:
            v = melted.loc[(melted[campus_col] == c) & (melted["Metric"] == metric), "Value"]
            vals.append(float(v.iloc[0]) if len(v) else 0)
        ax.bar(x + i * width, vals, width, label=metric)
    if n_campus <= 60:
        ax.set_xticks(x + width * (n_metrics - 1) / 2)
        ax.set_xticklabels([str(c) for c in campuses], rotation=45, ha="right", fontsize=7)
    else:
        ax.set_xticks([])
        ax.set_xlabel("Campuses (see per_campus.csv for identifiers)")
    ax.set_title(title, fontsize=11)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out_path, dpi=120)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Core: run one scenario for a single campus-type + year
# ---------------------------------------------------------------------------
def run_single_group_scenario(
    df_master, campus_type_code, year_val,
    campus_col, group_col, year_col, campus_type_col, campus_type_desc_col,
    id_cols, what_if_agent, intervention_agent, out_dir, change_reference=None, mode=None,
):
    """Run What-If, interventions and validation for one campus-type x year. Returns a summary dict."""
    change_reference = change_reference or {}
    mode = mode or BEST_OBSERVED
    out_dir = Path(out_dir)

    grp_mask = (df_master[campus_type_col] == campus_type_code) & (df_master[year_col] == year_val)
    grp_subset = df_master[grp_mask].copy()

    if grp_subset.empty:
        msg = f"No campuses for type={campus_type_code}, year={year_val}"
        print(f"  SKIP: {msg}")
        return {"status": "skipped", "campus_type_code": campus_type_code, "year": year_val, "reason": msg}

    out_dir.mkdir(parents=True, exist_ok=True)
    n_campuses = grp_subset[campus_col].nunique()
    grp_campuses = sorted(grp_subset[campus_col].unique().tolist())

    for metric in HIGHER_IS_BETTER + LOWER_IS_BETTER:
        if metric in grp_subset.columns:
            grp_subset[metric] = pd.to_numeric(grp_subset[metric], errors="coerce").replace(
                [np.inf, -np.inf], np.nan
            )
    numeric_cols = grp_subset.select_dtypes(include="number").columns.tolist()
    grp_avg = grp_subset[numeric_cols].mean()
    first_row = grp_subset.iloc[0]
    for c in grp_subset.columns:
        if c not in grp_avg.index:
            grp_avg[c] = first_row[c]

    code_str = str(campus_type_code)
    grp_avg[campus_col] = f"GRP_{code_str}"
    grp_avg[year_col] = year_val
    if campus_type_desc_col and campus_type_desc_col in grp_subset.columns:
        descs = grp_subset[campus_type_desc_col].dropna().unique()
        grp_avg[campus_type_desc_col] = descs[0] if len(descs) else ""

    baseline_row = grp_avg.copy()

    key_display = [
        "risk_score", "Total_SAT", "ERW_SAT", "Math_SAT",
        "Above_TSI_Both_Rate_SAT", "Part_Rate_SAT",
        "English_ACT", "Math_ACT", "Reading_ACT", "Science_ACT",
        "Compos_ACT", "Above_TSI_Both_Rate_ACT", "Part_Rate_ACT",
        "Max_Equity_Gap", "Campus_Dropout_2223", "Campus_Retention_2223",
    ]
    key_display = [c for c in key_display if c in baseline_row.index]
    pd.DataFrame({c: baseline_row[c] for c in key_display}, index=["Group Avg"]).to_csv(
        out_dir / "baseline_metrics.csv"
    )

    targets = mode.target_fn(grp_subset)
    target_rows = []
    for metric, target in targets.items():
        baseline_value = _num(baseline_row.get(metric))
        baseline_value = np.nan if baseline_value is None else baseline_value
        target_rows.append({
            "Metric": metric,
            "Direction": "lower" if metric in LOWER_IS_BETTER else "higher",
            "Baseline_Avg": baseline_value,
            "Target": target,
            "Delta": target - baseline_value,
        })
    pd.DataFrame(target_rows, columns=["Metric", "Direction", "Baseline_Avg", "Target", "Delta"]).to_csv(
        out_dir / "targets.csv", index=False
    )

    temp_df = pd.DataFrame([grp_avg]).reset_index(drop=True)
    agent = WhatIfAgent(
        df=temp_df, id_cols=id_cols, llm_client=what_if_agent.llm,
        risk_index_fn=lambda frame: pd.Series(np.nan, index=frame.index),
    )
    cfg = ScenarioConfig(level="campus", id_value=f"GRP_{code_str}", year=year_val)
    change = ScenarioChange(targets=targets, deltas={})

    type_label = code_str
    if campus_type_desc_col and campus_type_desc_col in grp_subset.columns:
        descs = grp_subset[campus_type_desc_col].dropna().unique()
        if len(descs):
            type_label = f"{code_str} - {descs[0]}"

    result, narrative = agent.run_scenario(
        cfg, change,
        scenario_description=(
            f"Group-average scenario using {mode.scenario_note} - "
            f"Campus Type {type_label}, Year {year_val}, {n_campuses} campuses. "
            "No scenario risk prediction is available."
        ),
    )
    if isinstance(agent.llm, StrictGeminiClient) and agent.llm.error:
        raise RuntimeError(agent.llm.error)
    scenario_row = result.scenario_row

    show_cols = list(dict.fromkeys(result.changed_columns + key_display))
    show_cols = [c for c in show_cols if c in baseline_row.index]
    comp_rows = []
    for c in show_cols:
        bv = baseline_row.get(c)
        sv = np.nan if c == "risk_score" else scenario_row.get(c)
        try:
            bv_f = float(bv) if pd.notna(bv) else np.nan
            sv_f = float(sv) if pd.notna(sv) else np.nan
            delta = sv_f - bv_f if pd.notna(bv_f) and pd.notna(sv_f) else np.nan
        except (TypeError, ValueError):
            bv_f = sv_f = delta = np.nan
        comp_rows.append({"Metric": c, "Baseline_Avg": bv_f, "Scenario": sv_f, "Delta": delta})
    pd.DataFrame(comp_rows).to_csv(out_dir / "comparison.csv", index=False)

    narrative_text = narrative or "(no LLM narrative)"
    (out_dir / "narrative.txt").write_text(narrative_text, encoding="utf-8")

    # --- Interventions from the baseline, then validation ---
    intervention_raw = intervention_agent.recommend(baseline_row, targets, type_label, year_val, n_campuses, mode)
    parsed, parse_error = parse_recommendations(intervention_raw)
    (out_dir / "interventions.json").write_text(
        json.dumps(parsed if parsed is not None else {"raw": intervention_raw}, indent=2, default=str),
        encoding="utf-8",
    )
    validation = validate_recommendations(parsed, parse_error, baseline_row, change_reference)
    (out_dir / "validation.json").write_text(json.dumps(validation, indent=2, default=str), encoding="utf-8")

    baseline_risk = _num(baseline_row.get("risk_score"))
    if baseline_risk is not None:
        save_risk_tile(baseline_risk, f"{type_label} - Baseline", out_dir / "risk_tile.png")

    per_campus_cols = [campus_col] + [c for c in key_display if c in grp_subset.columns]
    grp_subset[per_campus_cols].sort_values(campus_col).to_csv(out_dir / "per_campus.csv", index=False)

    chart_metrics = [m for m in ["risk_score", "Total_SAT", "Above_TSI_Both_Rate_SAT",
                                 "Campus_Dropout_2223"] if m in grp_subset.columns]
    if chart_metrics and n_campuses > 1:
        save_group_bar_chart(
            grp_subset, campus_col, chart_metrics,
            f"{type_label} - Year {year_val}", out_dir / "group_comparison.png"
        )

    summary = {
        "campus_type_code": campus_type_code,
        "campus_type_label": type_label,
        "year": year_val,
        "n_campuses": n_campuses,
        "campuses": grp_campuses,
        "baseline_risk": baseline_risk,
        "scenario_risk": None,
        "risk_delta": None,
        "risk_note": "Scenario risk is unavailable; the existing agent does not predict an updated risk_score.",
        "target_mode": mode.name,
        "target_strategy": mode.strategy,
        "target_count": len(targets),
        "narrative_excerpt": narrative_text[:500],
        "validation": validation,
        "status": "ok",
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    return summary


def validation_row(summary):
    v = summary["validation"]
    return {
        "campus_type_code": summary["campus_type_code"],
        "year": summary["year"],
        "parse_ok": v["parse_ok"],
        "schema_ok": v["schema_ok"],
        "oracle_problems": ",".join(v["oracle_problems"]),
        "predicted_problems": ",".join(v["predicted_problems"]),
        "precision": v["precision"],
        "recall": v["recall"],
        "hallucinated_codes": ",".join(v["unknown_or_ungrounded_codes"]),
        "value_mismatches": ",".join(v["value_mismatches"]),
        "wrong_direction": ",".join(v["wrong_direction"]),
        "implausible_effects": ",".join(e["code"] for e in v["implausible_effects"]),
    }


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------
def main(mode=None, default_outdir=None, description=None, dataset=None):
    mode = mode or BEST_OBSERVED
    default_outdir = default_outdir or PROJECT_DIR / "Batch_results_similarity_Gemini_v2"
    parser = argparse.ArgumentParser(description=description or "Batch What-If Agent (v2, with intervention validation)")
    parser.add_argument("--types", nargs="*", default=None,
                        help="Campus type codes to run (e.g. 11 12 21). Default: all.")
    parser.add_argument("--years", nargs="*", type=int, default=None,
                        help="Years to run (e.g. 2022 2023). Default: all.")
    parser.add_argument("--llm", default="Gemini",
                        help="LLM provider name (Mock, Gemini, Groq, ...). Default: Gemini")
    parser.add_argument("--outdir", default=str(default_outdir),
                        help=f"Root output directory. Default: {Path(default_outdir).name}/")
    parser.add_argument("--model", default="gemini-3.5-flash-lite",
                        help="Gemini model. Default: gemini-3.5-flash-lite (overrides GEMINI_MODEL in .env)")
    parser.add_argument("--resume", action="store_true",
                        help="Reuse groups in --outdir whose summary.json already has status ok.")
    args = parser.parse_args()

    providers = build_llm_providers(args.llm, args.model)
    llm_client = providers.get(args.llm)
    if llm_client is None:
        parser.error(f"LLM provider '{args.llm}' is unavailable; check its configuration (Gemini requires GEMINI_API_KEY).")
    if args.llm == "Gemini":
        llm_client = StrictGeminiClient(llm_client)
        try:
            llm_client.generate("Reply with OK.")
        except RuntimeError as exc:
            parser.error(str(exc))

    candidate_paths = [
        PROJECT_DIR / "phase3_predictions_ST_LLM.xlsx",
        PROJECT_DIR / "phase2_analytics_with_ACT_equity_ST.xlsx",
        PROJECT_DIR / "combined_year_dataset_cleaned_ST.xlsx",
    ]
    df_master = pd.DataFrame()
    loaded_path = None
    if dataset is not None:
        df_master, loaded_path = dataset, "<preloaded dataset>"
    for p in ([] if dataset is not None else candidate_paths):
        if p.exists():
            try:
                df_master = pd.read_excel(p)
                loaded_path = p
                break
            except Exception:
                pass
    if df_master.empty:
        print("ERROR: No analytics file found. Check candidate_paths.")
        sys.exit(1)
    print(f"Loaded: {loaded_path}  ({df_master.shape[0]} rows x {df_master.shape[1]} cols)")

    cols = list(df_master.columns)
    campus_col = find_first(cols, ["aicode", "campus"]) or "Campus"
    group_col = find_first(cols, ["group"]) or "Group"
    year_col = find_first(cols, ["year"]) or "year"
    campus_type_col = "Campus_Type" if "Campus_Type" in cols else None
    campus_type_desc_col = "Campus_Type_Description" if "Campus_Type_Description" in cols else None
    id_cols = {"campus": campus_col, "group": group_col, "year": year_col}

    if campus_type_col is None:
        print("ERROR: Column 'Campus_Type' not found in dataset.")
        sys.exit(1)

    change_reference = build_change_reference(df_master, campus_col, year_col)
    print("One-year improvement p90 (effect plausibility limits): "
          + ", ".join(f"{m}={v:.1f}" for m, v in change_reference.items()))

    all_types = sorted(df_master[campus_type_col].dropna().unique().tolist())
    all_years = sorted(df_master[year_col].dropna().astype(int).unique().tolist())

    if args.types:
        target_types = []
        for t in args.types:
            try:
                target_types.append(int(t))
            except ValueError:
                target_types.append(t)
        run_types = [t for t in all_types if t in target_types or str(t) in args.types]
    else:
        run_types = all_types
    run_years = args.years if args.years else all_years

    total = len(run_types) * len(run_years)
    print(f"Will run {total} scenarios  ({len(run_types)} types x {len(run_years)} years)")
    print(f"Output -> {args.outdir}")

    what_if_agent = WhatIfAgent(df=df_master, id_cols=id_cols, llm_client=llm_client)
    intervention_agent = BaselineInterventionAgent(llm_client)

    out_root = Path(args.outdir)
    out_root.mkdir(parents=True, exist_ok=True)

    results_index = []
    done = 0
    for type_code in run_types:
        for year_val in run_years:
            done += 1
            folder_name = f"CampusType_{type_code}_Year_{year_val}"
            folder_path = out_root / folder_name
            print(f"[{done}/{total}]  Type={type_code}  Year={year_val}  ->  {folder_name}")
            existing = folder_path / "summary.json"
            if args.resume and existing.exists():
                previous = json.loads(existing.read_text(encoding="utf-8"))
                if (previous.get("status") == "ok" and "validation" in previous
                        and previous.get("target_mode", BEST_OBSERVED.name) == mode.name):
                    results_index.append(previous)
                    continue
            try:
                summary = run_single_group_scenario(
                    df_master=df_master,
                    campus_type_code=type_code,
                    year_val=year_val,
                    campus_col=campus_col,
                    group_col=group_col,
                    year_col=year_col,
                    campus_type_col=campus_type_col,
                    campus_type_desc_col=campus_type_desc_col,
                    id_cols=id_cols,
                    what_if_agent=what_if_agent,
                    intervention_agent=intervention_agent,
                    out_dir=folder_path,
                    change_reference=change_reference,
                    mode=mode,
                )
                results_index.append(summary)
            except Exception as e:
                print(f"  ERROR: {e}")
                traceback.print_exc()
                results_index.append({
                    "campus_type_code": type_code,
                    "year": year_val,
                    "status": "error",
                    "error": str(e),
                })

    ok_rows = [r for r in results_index if r.get("status") == "ok"]
    validation_summary = aggregate_validation([r["validation"] for r in ok_rows])
    index_data = {
        "run_timestamp": datetime.now().isoformat(),
        "llm_provider": args.llm,
        "target_mode": mode.name,
        "target_strategy": mode.strategy,
        "model": args.model if args.llm == "Gemini" else None,
        "total_scenarios": total,
        "completed": len(ok_rows),
        "skipped": sum(1 for r in results_index if r.get("status") == "skipped"),
        "errors": sum(1 for r in results_index if r.get("status") == "error"),
        "validation": validation_summary,
        "results": results_index,
    }
    (out_root / "batch_index.json").write_text(json.dumps(index_data, indent=2, default=str), encoding="utf-8")

    if ok_rows:
        pd.DataFrame([{k: v for k, v in r.items() if k != "validation"} for r in ok_rows]).to_csv(
            out_root / "batch_summary.csv", index=False
        )
        pd.DataFrame([validation_row(r) for r in ok_rows]).to_csv(out_root / "validation_summary.csv", index=False)

    print(f"\nDone.  {index_data['completed']} ok / {index_data['skipped']} skipped / {index_data['errors']} errors")
    if ok_rows:
        print(f"Validation: precision={validation_summary['micro_precision']} recall={validation_summary['micro_recall']} "
              f"schema_ok={validation_summary['schema_ok_rate']}")
    print(f"Results in: {out_root.resolve()}")


if __name__ == "__main__":
    main()
