"""
Phase 2 ARI v2: Academic Risk Index rebuilt for the reviewer response
=====================================================================
Differences from phase2code_ST_LLM_WGHTS_NODROP_ARI_Validation_ML_1114_crsr.py:

1. Orientation. Dropout and (grade) retention are bad outcomes, so a higher percentile rank
   means higher risk. The earlier code scored them as 1 - percentile, i.e. inverted.
2. No static target. Next-year Campus_Type_risk_c is no longer a tuning target; campus type is
   an input and almost constant over time, which drove the earlier weights onto location.
3. Out-of-sample tuning. Weights are tuned only on year-t rows with t <= 2021 (targets up to
   2022). Year 2022 (target 2023) is held out; 2022-2023 rows are used for rank comparisons.
   Dropout and retention for 2024 are exact copies of 2023 in the source data, so no 2024
   outcome is used as a target.
4. Variants. Default, equal, tuned, tuned without dropout/retention (zeroed and re-tuned), and
   tuned without location are compared on the held-out rows, with persistence as a reference.

Input : dataset_phase1_ready.xlsx
Output: review_results_ari_v2/phase2_analytics_ARI_v2.xlsx
"""

from pathlib import Path

import numpy as np
import pandas as pd

pd.options.mode.chained_assignment = None

ROOT = Path(__file__).resolve().parent
RESULTS_DIR = ROOT / "review_results_ari_v2"
INPUT_PATH = ROOT / "dataset_phase1_ready.xlsx"
OUTPUT_PATH = RESULTS_DIR / "phase2_analytics_ARI_v2.xlsx"

COL_ERW, COL_MATH, COL_TOTAL = "ERW_SAT", "Math_SAT", "Total_SAT"
COL_TSI, COL_PART = "Above_TSI_Both_Rate", "Part_Rate"
COL_ACT_ENG, COL_ACT_MATH = "English_ACT", "Math_ACT"
COL_CAMPUS, COL_YEAR = "Campus", "year"
COL_DROPOUT, COL_RETENTION, COL_LOCATION = "Campus_Dropout_2223", "Campus_Retention_2223", "Campus_Type"

# component key -> (source column, output column, higher raw value means higher risk)
COMPONENT_SOURCES = {
    "sat_erw": (COL_ERW, "erw_risk_c", False),
    "sat_math": (COL_MATH, "math_risk_c", False),
    "act_eng": (COL_ACT_ENG, "act_eng_risk_c", False),
    "act_math": (COL_ACT_MATH, "act_math_risk_c", False),
    "tsi": (COL_TSI, "tsi_risk_c", False),
    "participation": (COL_PART, "part_risk_c", False),
    "dropout": (COL_DROPOUT, "Campus_Dropout_2223_risk_c", True),
    "retention": (COL_RETENTION, "Campus_Retention_2223_risk_c", True),  # grade retention: students held back
    "location": (COL_LOCATION, "Campus_Type_risk_c", False),  # NCES locale code ranked as an urban-to-rural ordinal
}
KEYS = list(COMPONENT_SOURCES) + ["decline"]

DEFAULT_WEIGHTS = {
    "sat_erw": 0.11, "sat_math": 0.11, "act_eng": 0.11, "act_math": 0.11, "tsi": 0.11,
    "participation": 0.10, "decline": 0.07, "dropout": 0.11, "retention": 0.11, "location": 0.06,
}
LAST_OUTCOME_YEAR = 2023   # 2024 dropout/retention are copies of 2023, so they are not real outcomes
TUNE_LAST_YEAR = 2021      # year-t rows used for tuning (targets up to 2022)
HOLDOUT_YEAR = 2022        # year-t rows scored against 2023 targets
RANK_YEARS = (2022, 2023)  # unseen years for rank-agreement comparisons
N_RANDOM, N_REFINE, REFINE_SIGMA, SEED = 300, 300, 0.05, 42
N_CV_FOLDS, TOLERANCE_PCT = 5, 10.0


def normalize_weights(weights):
    total = sum(weights.values())
    return {k: v / total for k, v in weights.items()} if total else dict(weights)


def minmax(series):
    s = pd.to_numeric(series, errors="coerce")
    if s.isna().all() or s.max() == s.min():
        return pd.Series(0.0, index=s.index)
    return (s - s.min()) / (s.max() - s.min())


def percentile_risk(df, col, higher_is_riskier):
    """Within-year percentile rank mapped to risk in [0, 1]."""
    pct = df.groupby(COL_YEAR)[col].transform(lambda s: s.rank(pct=True, method="average"))
    return pct if higher_is_riskier else 1.0 - pct


def decline_component(df):
    """Largest below-3-year-average drop across SAT/ACT/TSI measures, min-max scaled over all rows."""
    drops = []
    for col in (COL_ERW, COL_MATH, COL_ACT_ENG, COL_ACT_MATH, COL_TSI):
        if col in df.columns:
            roll = df.groupby(COL_CAMPUS)[col].rolling(window=3, min_periods=1).mean().reset_index(level=0, drop=True)
            drops.append((roll - df[col]).clip(lower=0))
    if not drops:
        return pd.Series(0.0, index=df.index)
    return minmax(pd.concat(drops, axis=1).max(axis=1).fillna(0.0))


def build_components(df):
    comps = {}
    for key, (col, _, riskier) in COMPONENT_SOURCES.items():
        comps[key] = percentile_risk(df, col, riskier) if col in df.columns else pd.Series(0.0, index=df.index)
    comps["decline"] = decline_component(df)
    return comps


def composite(matrix, weights):
    """Risk score (0-100). Missing components count as zero risk, as in the original index."""
    w = np.array([weights.get(k, 0.0) for k in matrix.columns])
    return pd.Series(np.clip(matrix.to_numpy() @ w, 0, 1) * 100.0, index=matrix.index)


def next_year_values(df, col):
    cur = pd.to_numeric(df[col], errors="coerce").groupby([df[COL_CAMPUS], df[COL_YEAR]]).mean()
    idx = pd.MultiIndex.from_arrays([df[COL_CAMPUS], df[COL_YEAR] + 1])
    return pd.Series(cur.reindex(idx).to_numpy(), index=df.index).where(df[COL_YEAR] + 1 <= LAST_OUTCOME_YEAR)


def spearman(a, b):
    m = a.notna() & b.notna()
    return float(a[m].corr(b[m], method="spearman")) if m.sum() > 2 else np.nan


def target_correlations(score, targets, mask):
    return {name: spearman(score[mask], t[mask]) for name, t in targets.items()}


def mean_score(score, targets, mask):
    vals = [v for v in target_correlations(score, targets, mask).values() if np.isfinite(v)]
    return float(np.mean(vals)) if vals else -9.0


def tune_weights(matrix, targets, mask, active_keys, defaults):
    """Random search, non-negative regression and hill-climbing on mean Spearman over `mask` rows only.

    Higher risk should go with higher next-year dropout and retention, so every target has direction +1.
    """
    keys = list(active_keys)
    rng = np.random.default_rng(SEED)
    candidates = []

    def norm(v):
        v = np.clip(np.asarray(v, dtype=float), 0, None)
        return None if v.sum() <= 0 else dict(zip(keys, v / v.sum()))

    def evaluate(w, method):
        sc = mean_score(composite(matrix, w), targets, mask)
        candidates.append({**{k: w.get(k, 0.0) for k in matrix.columns}, "score": sc, "method": method})
        return sc

    best = norm([defaults[k] for k in keys])
    best_score = evaluate(best, "default")
    for _ in range(N_RANDOM):
        cand = norm(rng.random(len(keys)))
        sc = evaluate(cand, "random")
        if sc > best_score:
            best, best_score = cand, sc

    composite_target = pd.concat([(t - t[mask].mean()) / t[mask].std() for t in targets.values()], axis=1).mean(axis=1)
    rows = mask & composite_target.notna()
    X, y = matrix.loc[rows, keys].to_numpy(), composite_target[rows].to_numpy()
    if rows.sum() > len(keys):
        try:
            from sklearn.linear_model import LinearRegression
            coef = LinearRegression(positive=True).fit(X, y).coef_
        except ImportError:
            from scipy.optimize import nnls
            coef, _ = nnls(X - X.mean(axis=0), y - y.mean())
        cand = norm(coef)
        if cand is not None:
            sc = evaluate(cand, "linear_regression")
            if sc > best_score:
                best, best_score = cand, sc
        for _ in range(N_REFINE):
            cand = norm(np.array([best[k] for k in keys]) + rng.normal(0, REFINE_SIGMA, len(keys)))
            if cand is not None:
                sc = evaluate(cand, "refine")
                if sc > best_score:
                    best, best_score = cand, sc
    return {k: best.get(k, 0.0) for k in matrix.columns}, best_score, candidates


def drop_and_renormalize(weights, drop):
    return normalize_weights({k: (0.0 if k in drop else v) for k, v in weights.items()})


def tier(score):
    return "Tier1" if score > 55 else "Tier2" if score >= 48 else "Tier3"


def variant_tables(df, matrix, targets, variants, train, hold):
    """Per-variant correlation with next-year outcomes, plus rank agreement with the tuned variant."""
    persistence = {name: pd.to_numeric(df[col], errors="coerce") for name, col in
                   (("Dropout", COL_DROPOUT), ("Retention", COL_RETENTION)) if col in df.columns}
    scores = {name: composite(matrix, w) for name, w in variants.items()}
    rows = []
    for name, sc in scores.items():
        row = {"variant": name, "dev_mean_spearman": mean_score(sc, targets, train),
               "holdout_mean_spearman": mean_score(sc, targets, hold)}
        for part, mask in (("dev", train), ("holdout", hold)):
            for target, value in target_correlations(sc, targets, mask).items():
                row[f"{part}_{target}"] = value
        rows.append(row)
    ref = {"variant": "persistence (raw value this year)"}
    for part, mask in (("dev", train), ("holdout", hold)):
        vals = {n: spearman(persistence[n], targets[n].where(mask)) for n in targets if n in persistence}
        ref[f"{part}_mean_spearman" if part == "dev" else "holdout_mean_spearman"] = float(np.mean(list(vals.values())))
        for n, v in vals.items():
            ref[f"{part}_{n}"] = v
    rows.append(ref)

    unseen = df[COL_YEAR].isin(RANK_YEARS)
    last = df.index[df[COL_YEAR] == max(RANK_YEARS)]
    top_n = max(1, int(0.1 * len(last)))
    agreement = []
    for name, sc in scores.items():
        if name == "tuned":
            continue
        top_ref = set(scores["tuned"].loc[last].nlargest(top_n).index)
        top_alt = set(sc.loc[last].nlargest(top_n).index)
        agreement.append({
            "variant": name, "years": f"{min(RANK_YEARS)}-{max(RANK_YEARS)}",
            "spearman_vs_tuned": spearman(scores["tuned"][unseen], sc[unseen]),
            f"top_decile_overlap_{max(RANK_YEARS)}": len(top_ref & top_alt) / top_n,
            f"tier_changes_{max(RANK_YEARS)}": int((scores["tuned"].loc[last].map(tier) != sc.loc[last].map(tier)).sum()),
            "n_rows": int(unseen.sum()),
        })
    return pd.DataFrame(rows), pd.DataFrame(agreement)


def orientation_check(df, comps):
    """Spearman between each component and its raw variable: should be + for risk-up-with-value columns."""
    rows = []
    for key, (col, out, riskier) in COMPONENT_SOURCES.items():
        if col in df.columns:
            rows.append({"component": key, "raw_column": col, "higher_raw_is_riskier": riskier,
                         "spearman_component_vs_raw": spearman(comps[key], pd.to_numeric(df[col], errors="coerce")),
                         "expected_sign": "+" if riskier else "-"})
    return pd.DataFrame(rows)


def accuracy_metrics(actual, pred, current):
    err = pred - actual
    ss_tot = float(((actual - actual.mean()) ** 2).sum())
    nonzero = actual != 0
    rel = (err[nonzero].abs() / actual[nonzero].abs()) * 100.0
    moved = (actual - current) != 0
    return {
        "n": int(len(actual)), "MAE": float(err.abs().mean()), "RMSE": float(np.sqrt((err ** 2).mean())),
        "R2": 1 - float((err ** 2).sum()) / ss_tot if ss_tot > 0 else np.nan,
        f"Accuracy_within_{TOLERANCE_PCT:g}%": float((rel <= TOLERANCE_PCT).mean() * 100.0) if len(rel) else np.nan,
        "Pearson_r": float(actual.corr(pred)) if pred.std() > 0 else np.nan,
        "Spearman_r": float(actual.corr(pred, method="spearman")) if pred.std() > 0 else np.nan,
        "Direction_accuracy_%": float((np.sign((actual - current)[moved]) == np.sign((pred - current)[moved])).mean() * 100.0)
        if moved.any() else np.nan,
    }


def next_year_accuracy(df):
    """Predict year t+1 dropout/retention from year-t ARI with campus-grouped CV, against persistence."""
    campus_year = df.groupby([COL_CAMPUS, COL_YEAR], as_index=False)["risk_score"].mean()
    metrics, preds = [], []
    for col, label in ((COL_DROPOUT, "Dropout"), (COL_RETENTION, "Retention")):
        if col not in df.columns:
            continue
        cur = pd.to_numeric(df[col], errors="coerce").groupby([df[COL_CAMPUS], df[COL_YEAR]]).mean()
        v = campus_year.copy()
        v["target"] = label
        v["actual_current"] = cur.reindex(pd.MultiIndex.from_arrays([v[COL_CAMPUS], v[COL_YEAR]])).to_numpy()
        v["actual_next_year"] = cur.reindex(pd.MultiIndex.from_arrays([v[COL_CAMPUS], v[COL_YEAR] + 1])).to_numpy()
        v = v.dropna(subset=["risk_score", "actual_current", "actual_next_year"]).reset_index(drop=True)
        v = v[v[COL_YEAR] + 1 <= LAST_OUTCOME_YEAR].reset_index(drop=True)
        if len(v) < 3:
            continue
        campuses = v[COL_CAMPUS].unique()
        fold_of = dict(zip(np.random.default_rng(SEED).permutation(campuses), np.arange(len(campuses)) % N_CV_FOLDS))
        folds = v[COL_CAMPUS].map(fold_of)
        v["predicted_next_year"] = np.nan
        for f in range(N_CV_FOLDS):
            test, train = folds == f, folds != f
            if test.any() and train.sum() > 1 and v.loc[train, "risk_score"].nunique() > 1:
                slope, intercept = np.polyfit(v.loc[train, "risk_score"], v.loc[train, "actual_next_year"], 1)
                v.loc[test, "predicted_next_year"] = intercept + slope * v.loc[test, "risk_score"]
        v = v.dropna(subset=["predicted_next_year"])
        metrics.append({"target": label, "model": "ARI linear regression (campus CV)",
                        **accuracy_metrics(v["actual_next_year"], v["predicted_next_year"], v["actual_current"])})
        metrics.append({"target": label, "model": "Baseline: same as current year",
                        **accuracy_metrics(v["actual_next_year"], v["actual_current"], v["actual_current"])})
        preds.append(v)
    return pd.DataFrame(metrics), (pd.concat(preds, ignore_index=True) if preds else pd.DataFrame())


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    print("Loading:", INPUT_PATH)
    df = pd.read_excel(INPUT_PATH, engine="openpyxl")
    for c in (COL_ERW, COL_MATH, COL_TOTAL, COL_TSI, COL_PART, COL_ACT_ENG, COL_ACT_MATH):
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=[COL_CAMPUS, COL_YEAR])
    df[COL_YEAR] = pd.to_numeric(df[COL_YEAR], errors="coerce")
    df = df.dropna(subset=[COL_YEAR]).astype({COL_YEAR: int}).sort_values([COL_CAMPUS, COL_YEAR]).reset_index(drop=True)
    print("Shape:", df.shape)

    comps = build_components(df)
    matrix = pd.DataFrame({k: comps[k].fillna(0.0) for k in KEYS})
    targets = {label: next_year_values(df, col) for label, col in (("Dropout", COL_DROPOUT), ("Retention", COL_RETENTION))
               if col in df.columns}
    train = df[COL_YEAR] <= TUNE_LAST_YEAR
    hold = df[COL_YEAR] == HOLDOUT_YEAR
    defaults = normalize_weights(DEFAULT_WEIGHTS)

    tuned, tuned_score, candidates = tune_weights(matrix, targets, train, KEYS, defaults)
    print(f"Tuned on years <= {TUNE_LAST_YEAR}: dev score={tuned_score:.4f}\n  {({k: round(v, 3) for k, v in tuned.items()})}")
    retuned, retuned_score, _ = tune_weights(matrix, targets, train, [k for k in KEYS if k not in ("dropout", "retention")], defaults)
    print(f"Re-tuned without dropout/retention: dev score={retuned_score:.4f}")

    variants = {
        "default": defaults,
        "equal": {k: 1.0 / len(KEYS) for k in KEYS},
        "tuned": tuned,
        "tuned_zero_dropout_retention": drop_and_renormalize(tuned, ("dropout", "retention")),
        "retuned_without_dropout_retention": retuned,
        "tuned_without_location": drop_and_renormalize(tuned, ("location",)),
    }
    validation_df, agreement_df = variant_tables(df, matrix, targets, variants, train, hold)
    print(validation_df.round(4).to_string(index=False))
    print(agreement_df.round(4).to_string(index=False))

    for key, (_, out, _) in COMPONENT_SOURCES.items():
        df[out] = comps[key]
    df["decline_c"] = comps["decline"]
    df["risk_score"] = composite(matrix, tuned)
    df["sat_risk_score"] = ((df["erw_risk_c"].fillna(0.0) + df["math_risk_c"].fillna(0.0)) / 2.0) * 100.0
    df["act_risk_score"] = ((df["act_eng_risk_c"].fillna(0.0) + df["act_math_risk_c"].fillna(0.0)) / 2.0) * 100.0
    df["tsi"] = df["tsi_risk_c"].fillna(0.0) * 100.0

    orientation_df = orientation_check(df, comps)
    print(orientation_df.round(3).to_string(index=False))
    accuracy_df, predictions_df = next_year_accuracy(df)
    print(accuracy_df.round(4).to_string(index=False))

    weights_df = pd.DataFrame({name: pd.Series(w) for name, w in variants.items()}).rename_axis("component").reset_index()
    risk_cols = [COL_CAMPUS, COL_YEAR, "risk_score"] + [out for _, out, _ in COMPONENT_SOURCES.values()] + [
        "decline_c", "sat_risk_score", "act_risk_score", "tsi"]
    with pd.ExcelWriter(OUTPUT_PATH, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="full_dataset_with_metrics", index=False)
        df[[c for c in risk_cols if c in df.columns]].to_excel(writer, sheet_name="risk_index", index=False)
        weights_df.to_excel(writer, sheet_name="weights_used", index=False)
        pd.DataFrame(candidates).to_excel(writer, sheet_name="WEIGHTS", index=False)
        orientation_df.to_excel(writer, sheet_name="ari_orientation_check", index=False)
        validation_df.to_excel(writer, sheet_name="ari_variant_validation", index=False)
        agreement_df.to_excel(writer, sheet_name="ari_variant_rank_agreement", index=False)
        if not accuracy_df.empty:
            accuracy_df.to_excel(writer, sheet_name="next_year_accuracy", index=False)
            predictions_df.to_excel(writer, sheet_name="next_year_predictions", index=False)
    print("Saved:", OUTPUT_PATH)


if __name__ == "__main__":
    main()
