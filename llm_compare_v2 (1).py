"""
LLM recommendation evaluation v2 (reviewer response, Comment 6)
===============================================================
Runs several LLM providers on identical prompts for a sample of campus-type x year groups,
repeats each call, scores every response with the automated validator from
batch_whatif_agent_similarity_scores_v2.py, and reports metrics with campus-group bootstrap
confidence intervals. It does not replace the existing scripts.

Checks per response (all automatic)
-----------------------------------
  parse / schema validity        JSON parses and every recommendation has the required fields
  hallucinated codes             problem codes that are not defined for the group or have no data
  recommendation validity        precision / recall / F1 of reported problems against the
                                 problems implied by the threshold rules on the group baseline
  factual consistency            the cited baseline value must match the data (max(0.5, 2%))
  direction                      expected change must move the metric the right way
  effect plausibility            claimed change must not exceed the 90th percentile of observed
                                 one-year improvements for that metric

Reference points that need no API
---------------------------------
  rule_template      rule-derived recommendations with half of the smaller of (gap to target,
                     p90 one-year improvement). Shows the ceiling of these automatic checks.
  canned_response    the same two recommendations for every group, ignoring the data
                     (negative control).

These checks mostly measure instruction following: the trigger rules are in the prompt. They do
not measure usefulness, feasibility or pedagogical soundness; that needs expert review.

Usage
-----
    python llm_compare_v2.py --providers Gemini Groq --groups 30 --reps 3
    python llm_compare_v2.py --providers Mock --groups 10 --reps 2 --no-references
    python llm_compare_v2.py --resume          # reuse responses already saved in raw_responses.jsonl
Provider names: Gemini, Groq, ChatGPT, "MS Copilot", Claude, Mock. Keys come from environment
variables or .env; providers without a usable key are skipped with a message.
"""

import argparse
import hashlib
import itertools
import json
import re
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import batch_whatif_agent_similarity_scores_v2 as v2

DEFAULT_DATA = v2.PROJECT_DIR / "phase3_predictions_ST_LLM.xlsx"
RESULTS_DIR = v2.PROJECT_DIR / "review_results_llm_compare_v2"
DEFAULT_PROVIDERS = ("Gemini", "Groq", "ChatGPT", "MS Copilot")
REFERENCES = ("rule_template", "canned_response")
SEED = 42
ERROR_PREFIXES = ("[LLMClient]", "LLM provider not configured", "[Error", "Error:")
# SDK wrappers return errors as text such as "[GroqLLMClient] Error: ..."
ERROR_TAG = re.compile(r"^\s*\[[\w .-]+\]\s*(error|connection error|no json|failed|warning)", re.IGNORECASE)
COLS = ["tp", "fp", "unk", "fn", "reported", "vm", "wd", "imp", "schema_ok", "parse_ok", "runs"]
METRICS = ("precision", "recall", "f1", "hallucination_rate", "value_mismatch_rate",
           "wrong_direction_rate", "implausible_rate", "schema_ok_rate", "parse_ok_rate")

CANNED_RESPONSE = json.dumps({
    "recommendations": [
        {"problem_code": "LOW_TSI_SAT", "baseline_value": 0, "intervention": "Run a TSI bootcamp.",
         "expected_change": 10, "effect": "Improve readiness."},
        {"problem_code": "HIGH_DROPOUT", "baseline_value": 0, "intervention": "Add mentoring.",
         "expected_change": -1, "effect": "Reduce dropout."},
    ],
    "summary_for_leaders": "Generic recommendations.",
})


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
def group_inputs(df, campus_col, type_col, desc_col, year_col, type_code, year):
    """Baseline row, targets and prompt for one group, built as the v2 batch builds them."""
    subset = df[(df[type_col] == type_code) & (df[year_col] == year)].copy()
    if subset.empty:
        return None
    for metric in v2.HIGHER_IS_BETTER + v2.LOWER_IS_BETTER:
        if metric in subset.columns:
            subset[metric] = pd.to_numeric(subset[metric], errors="coerce").replace([np.inf, -np.inf], np.nan)
    baseline = subset[subset.select_dtypes(include="number").columns].mean()
    targets = v2.BEST_OBSERVED.target_fn(subset)
    label = str(type_code)
    if desc_col and desc_col in subset.columns:
        descs = subset[desc_col].dropna().unique()
        if len(descs):
            label = f"{type_code} - {descs[0]}"
    n_campuses = int(subset[campus_col].nunique())
    prompt = v2.build_intervention_prompt(baseline, targets, label, year, n_campuses, v2.BEST_OBSERVED)
    return {"baseline": baseline, "targets": targets, "prompt": prompt}


def sample_groups(df, type_col, year_col, n, seed=SEED):
    pairs = sorted({(t, int(y)) for t, y in zip(df[type_col], df[year_col]) if pd.notna(t) and pd.notna(y)})
    if n >= len(pairs):
        return pairs
    rng = np.random.default_rng(seed)
    picked = rng.choice(len(pairs), size=n, replace=False)
    return [pairs[i] for i in sorted(picked)]


def group_key(type_code, year):
    return f"{type_code}|{year}"


# ---------------------------------------------------------------------------
# Reference recommenders (no API)
# ---------------------------------------------------------------------------
def template_recommendations(baseline, targets, change_reference):
    recs = []
    for code, value in v2.detect_problems(baseline).items():
        metric, op, _ = v2.PROBLEM_RULES[code]
        direction = -1.0 if op == ">" else 1.0
        sizes = []
        if metric in targets:
            sizes.append(abs(targets[metric] - value))
        if change_reference.get(metric):
            sizes.append(change_reference[metric])
        sizes = [s for s in sizes if s and s > 0]
        change = direction * (0.5 * min(sizes) if sizes else 1.0)
        recs.append({"problem_code": code, "baseline_value": round(float(value), 2),
                     "intervention": f"Targeted support to improve {metric}.",
                     "expected_change": round(change, 2), "effect": f"Move {metric} toward the benchmark."})
    return json.dumps({"recommendations": recs, "summary_for_leaders": "Rule-derived template."})


# ---------------------------------------------------------------------------
# Calling models
# ---------------------------------------------------------------------------
def is_error_response(text):
    return (not isinstance(text, str) or not text.strip() or text.startswith(ERROR_PREFIXES)
            or bool(ERROR_TAG.match(text)))


def call_model(client, prompt, retries=2, backoff=(5, 15)):
    """Return (text, error). Retries transient failures; treats SDK error strings as failures."""
    last = "unknown error"
    for attempt in range(retries + 1):
        try:
            out = client.generate(prompt)
            if not is_error_response(out):
                return out, None
            last = (out[:200] if isinstance(out, str) and out.strip() else "unusable response")
        except Exception as exc:
            last = f"{type(exc).__name__}: {exc}"
        if attempt < retries:
            time.sleep(backoff[min(attempt, len(backoff) - 1)])
    return None, last


def describe_client(name, client):
    inner = getattr(client, "client", None) if isinstance(client, v2.StrictGeminiClient) else client
    return {
        "provider": name,
        "model": getattr(inner, "model", None) or getattr(inner, "deployment", None),
        "temperature": getattr(inner, "temperature", None),
        "max_tokens": getattr(inner, "max_output_tokens", None) or getattr(inner, "max_tokens", None),
    }


def load_cache(path):
    cache = {}
    if Path(path).exists():
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                if not is_error_response(rec.get("response")):
                    cache[(rec["provider"], rec["group"], rec["rep"])] = rec
    return cache


# ---------------------------------------------------------------------------
# Scoring and statistics
# ---------------------------------------------------------------------------
def counts_from_validation(v):
    tp, fp = len(v["true_positives"]), len(v["false_positives"])
    return {"tp": tp, "fp": fp, "unk": len(v["unknown_or_ungrounded_codes"]), "fn": len(v["false_negatives"]),
            "reported": tp + fp, "vm": len(v["value_mismatches"]), "wd": len(v["wrong_direction"]),
            "imp": len(v["implausible_effects"]), "schema_ok": int(bool(v["schema_ok"])),
            "parse_ok": int(bool(v["parse_ok"])), "runs": 1}


def score_response(raw, baseline, change_reference):
    parsed, err = v2.parse_recommendations(raw)
    return v2.validate_recommendations(parsed, err, baseline, change_reference)


def metrics_from_sums(s):
    def ratio(a, b):
        return a / b if b > 0 else np.nan
    return {
        "precision": ratio(s["tp"], s["tp"] + s["fp"] + s["unk"]),
        "recall": ratio(s["tp"], s["tp"] + s["fn"]),
        "f1": ratio(2 * s["tp"], 2 * s["tp"] + s["fp"] + s["unk"] + s["fn"]),
        "hallucination_rate": ratio(s["unk"], s["reported"] + s["unk"]),
        "value_mismatch_rate": ratio(s["vm"], s["reported"]),
        "wrong_direction_rate": ratio(s["wd"], s["reported"]),
        "implausible_rate": ratio(s["imp"], s["reported"]),
        "schema_ok_rate": ratio(s["schema_ok"], s["runs"]),
        "parse_ok_rate": ratio(s["parse_ok"], s["runs"]),
    }


def bootstrap_metrics(group_matrix, n_boot=1000, seed=SEED):
    """Point estimates and 95% intervals from a (groups x COLS) count matrix, resampling groups."""
    group_matrix = np.asarray(group_matrix, float)
    n = len(group_matrix)
    point = metrics_from_sums(dict(zip(COLS, group_matrix.sum(axis=0))))
    rng = np.random.default_rng(seed)
    draws = {m: [] for m in METRICS}
    for _ in range(n_boot):
        sums = group_matrix[rng.integers(0, n, n)].sum(axis=0)
        for m, value in metrics_from_sums(dict(zip(COLS, sums))).items():
            draws[m].append(value)
    out = {}
    for m in METRICS:
        arr = np.array(draws[m], float)
        lo, hi = (np.nanpercentile(arr, [2.5, 97.5]) if np.isfinite(arr).any() else (np.nan, np.nan))
        out[m] = (point[m], float(lo), float(hi))
    return out


def group_f1(matrix):
    """Per-group F1 over a group's runs; a group with nothing expected and nothing reported scores 1."""
    tp, fp, unk, fn = matrix[:, 0], matrix[:, 1], matrix[:, 2], matrix[:, 3]
    denom = 2 * tp + fp + unk + fn
    return np.where(denom > 0, 2 * tp / np.where(denom > 0, denom, 1), 1.0)


def paired_group_difference(f1_a, f1_b, n_boot=1000, seed=SEED):
    diff = np.asarray(f1_a, float) - np.asarray(f1_b, float)
    rng = np.random.default_rng(seed)
    boots = np.array([diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(n_boot)])
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return float(diff.mean()), float(lo), float(hi)


def jaccard(a, b):
    a, b = set(a), set(b)
    return 1.0 if not a and not b else len(a & b) / len(a | b)


def consistency(sets_by_group):
    """Mean pairwise Jaccard of reported problem sets across repeats, and share of groups with identical sets."""
    scores, identical = [], []
    for sets in sets_by_group.values():
        if len(sets) < 2:
            continue
        pairs = [jaccard(a, b) for a, b in itertools.combinations(sets, 2)]
        scores.append(float(np.mean(pairs)))
        identical.append(all(set(s) == set(sets[0]) for s in sets))
    return (float(np.mean(scores)) if scores else np.nan, float(np.mean(identical)) if identical else np.nan, len(scores))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Compare LLM providers with the automated recommendation validator")
    parser.add_argument("--providers", nargs="*", default=list(DEFAULT_PROVIDERS))
    parser.add_argument("--groups", type=int, default=30, help="Random sample of campus-type x year groups")
    parser.add_argument("--reps", type=int, default=3, help="Repeated calls per provider and group")
    parser.add_argument("--data", default=str(DEFAULT_DATA))
    parser.add_argument("--gemini-model", default="gemini-3.5-flash-lite")
    parser.add_argument("--model-override", nargs="*", default=[], metavar="PROVIDER=MODEL",
                        help='Set a provider\'s model, e.g. Groq=openai/gpt-oss-120b')
    parser.add_argument("--min-interval", type=float, default=2.0, help="Seconds between calls to non-Gemini providers")
    parser.add_argument("--n-boot", type=int, default=1000)
    parser.add_argument("--no-references", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    raw_path = RESULTS_DIR / "raw_responses.jsonl"
    cache = load_cache(raw_path) if args.resume else {}
    if not args.resume and raw_path.exists():
        raw_path.rename(raw_path.with_name(f"raw_responses_{datetime.now():%Y%m%d_%H%M%S}.jsonl"))

    print("Loading:", args.data)
    df = pd.read_excel(args.data)
    campus_col = v2.find_first(list(df.columns), ["aicode", "campus"]) or "Campus"
    year_col = v2.find_first(list(df.columns), ["year"]) or "year"
    type_col = "Campus_Type"
    desc_col = "Campus_Type_Description" if "Campus_Type_Description" in df.columns else None
    change_reference = v2.build_change_reference(df, campus_col, year_col)

    groups = {}
    for type_code, year in sample_groups(df, type_col, year_col, args.groups):
        inputs = group_inputs(df, campus_col, type_col, desc_col, year_col, type_code, year)
        if inputs is not None:
            groups[group_key(type_code, year)] = inputs
    print(f"{len(groups)} groups, {args.reps} repeats per provider")
    (RESULTS_DIR / "prompts.jsonl").write_text(
        "\n".join(json.dumps({"group": k, "prompt": g["prompt"]}) for k, g in groups.items()), encoding="utf-8")
    first_prompt = next(iter(groups.values()))["prompt"]
    (RESULTS_DIR / "prompt_example.txt").write_text(first_prompt, encoding="utf-8")

    available = v2.build_llm_providers(None, args.gemini_model)
    clients, skipped = {}, []
    for name in args.providers:
        client = available.get(name)
        if client is None:
            skipped.append(name)
            continue
        clients[name] = v2.StrictGeminiClient(client) if name == "Gemini" else client
    overrides = dict(item.split("=", 1) for item in args.model_override if "=" in item)
    for name, model in overrides.items():
        if name in clients:
            target = clients[name].client if isinstance(clients[name], v2.StrictGeminiClient) else clients[name]
            target.model = model
    if skipped:
        print("Skipped (no usable client or key):", ", ".join(skipped))

    records = []  # one row per response
    sets_by_provider = {}

    def add_record(provider, key, rep, raw, error):
        g = groups[key]
        row = {"provider": provider, "group": key, "rep": rep, "call_error": error}
        if raw is not None:
            v = score_response(raw, g["baseline"], change_reference)
            row.update(counts_from_validation(v))
            row["predicted"] = v["predicted_problems"]
            sets_by_provider.setdefault(provider, {}).setdefault(key, []).append(v["predicted_problems"])
        records.append(row)

    for name, client in clients.items():
        last_call = 0.0
        failures, successes, aborted = 0, 0, False
        for key, g in groups.items():
            if aborted:
                break
            for rep in range(args.reps):
                cached = cache.get((name, key, rep))
                if cached:
                    add_record(name, key, rep, cached["response"], None)
                    successes += 1
                    continue
                if name != "Gemini":
                    time.sleep(max(0.0, args.min_interval - (time.monotonic() - last_call)))
                last_call = time.monotonic()
                raw, error = call_model(client, g["prompt"])
                with raw_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"provider": name, "group": key, "rep": rep, "response": raw, "error": error,
                                         "timestamp": datetime.now().isoformat()}) + "\n")
                add_record(name, key, rep, raw, error)
                failures, successes = (failures + 1, successes) if error else (0, successes + 1)
                if failures >= 2 and successes == 0:
                    print(f"  {name}: stopping after {failures} failed calls with no success ({error})")
                    aborted = True
                    break
            print(f"  {name}: group {key} done")

    if not args.no_references:
        for key, g in groups.items():
            add_record("rule_template", key, 0, template_recommendations(g["baseline"], g["targets"], change_reference), None)
            add_record("canned_response", key, 0, CANNED_RESPONSE, None)

    runs = pd.DataFrame(records)
    scored = runs[runs["call_error"].isna()] if "call_error" in runs else runs
    summary_rows, group_f1_by_provider, call_rows = [], {}, []
    for provider in runs["provider"].unique():
        sub = scored[scored["provider"] == provider]
        n_calls = int((runs["provider"] == provider).sum())
        call_rows.append({"provider": provider, "calls": n_calls, "failed_calls": n_calls - len(sub)})
        if sub.empty:
            continue
        per_group = sub.groupby("group")[COLS].sum()
        stats = bootstrap_metrics(per_group.to_numpy(), args.n_boot)
        row = {"provider": provider, "groups": len(per_group), "scored_runs": len(sub)}
        for m, (point, lo, hi) in stats.items():
            row[m] = point
            row[f"{m}_ci_low"], row[f"{m}_ci_high"] = lo, hi
        mean_j, share_same, n_multi = consistency(sets_by_provider.get(provider, {}))
        row.update({"mean_set_jaccard_across_reps": mean_j, "share_groups_identical_across_reps": share_same})
        summary_rows.append(row)
        f1 = pd.Series(group_f1(sub.groupby("group")[COLS[:4]].sum().to_numpy()), index=per_group.index)
        group_f1_by_provider[provider] = f1

    pair_rows = []
    for a, b in itertools.combinations(group_f1_by_provider, 2):
        common = group_f1_by_provider[a].index.intersection(group_f1_by_provider[b].index)
        if len(common) >= 5:
            mean, lo, hi = paired_group_difference(group_f1_by_provider[a][common], group_f1_by_provider[b][common], args.n_boot)
            pair_rows.append({"provider_a": a, "provider_b": b, "groups": len(common), "mean_f1_diff_a_minus_b": mean,
                              "ci95_low": lo, "ci95_high": hi, "significant": bool(lo > 0 or hi < 0)})

    summary = pd.DataFrame(summary_rows)
    configs = pd.DataFrame([describe_client(n, c) for n, c in clients.items()])
    meta = pd.DataFrame({"setting": ["run_time", "groups", "reps", "seed", "data", "bootstrap_resamples", "prompt_sha256", "skipped_providers"],
                         "value": [datetime.now().isoformat(), len(groups), args.reps, SEED, args.data, args.n_boot,
                                   hashlib.sha256("".join(g["prompt"] for g in groups.values()).encode()).hexdigest(), ", ".join(skipped)]})
    with pd.ExcelWriter(RESULTS_DIR / "llm_compare_v2.xlsx", engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="summary", index=False)
        pd.DataFrame(pair_rows).to_excel(writer, sheet_name="pairwise_f1", index=False)
        pd.DataFrame(call_rows).to_excel(writer, sheet_name="call_failures", index=False)
        configs.to_excel(writer, sheet_name="model_config", index=False)
        meta.to_excel(writer, sheet_name="config", index=False)
        runs.drop(columns=["predicted"], errors="ignore").to_excel(writer, sheet_name="per_response", index=False)
    show = [c for c in ("provider", "groups", "scored_runs", "precision", "recall", "f1", "hallucination_rate",
                        "value_mismatch_rate", "wrong_direction_rate", "implausible_rate", "schema_ok_rate",
                        "mean_set_jaccard_across_reps") if c in summary.columns]
    print(summary[show].round(3).to_string(index=False))
    print("Saved:", RESULTS_DIR / "llm_compare_v2.xlsx")


if __name__ == "__main__":
    main()
