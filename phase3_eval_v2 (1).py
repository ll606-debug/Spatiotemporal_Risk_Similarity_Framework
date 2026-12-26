"""
Phase 3 forecasting evaluation v2 (reviewer response)
=====================================================
A separate, scale-aware evaluation of next-year SAT/ACT forecasts. It does not replace the
existing Phase 3 scripts.

What it does differently
------------------------
1. Rolling-origin splits. For each test year T: tune on year T-1 using models trained on years
   <= T-2, refit on years <= T-1, predict T. Years after 2023 are excluded because 2024
   dropout/retention (and SAT) values are copies of 2023.
2. Persistence baseline without leakage. "Same as last year" is scored only on rows that have a
   real lag-1 value; every model is scored on exactly those rows.
3. Scale-aware metrics. Errors are reported as a share of each exam's scale, as skill relative to
   persistence, and as accuracy within a tolerance of 5% of the scale (SAT section +/-30, ACT +/-1.75).
4. Paired campus-level bootstrap intervals for each model's MAE minus persistence's, and for
   KNN minus Random Forest.
5. A data check: how often a value repeats the previous year. SAT repeats in some years, so
   those test years say little about modelling skill; `new_value_share` flags them.
6. Missing values: median imputation plus missing-indicator columns, fitted on training rows only
   (the original script filled with 0).

Input : dataset_phase1_ready.xlsx
Output: review_results_phase3_v2/phase3_eval_v2.xlsx

Usage
-----
    python phase3_eval_v2.py
    python phase3_eval_v2.py --origins 2022 2023 --n-boot 500 --no-tune
"""

import argparse
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

try:
    import xgboost as xgb
    HAS_XGB = True
except Exception:
    HAS_XGB = False

ROOT = Path(__file__).resolve().parent
INPUT_PATH = ROOT / "dataset_phase1_ready.xlsx"
RESULTS_DIR = ROOT / "review_results_phase3_v2"
OUTPUT_PATH = RESULTS_DIR / "phase3_eval_v2.xlsx"

COL_CAMPUS, COL_YEAR = "Campus", "year"
# target -> scale range used to normalise errors (SAT sections 200-800, SAT total 400-1600, ACT 1-36)
TARGETS = {"ERW_SAT": 600.0, "Math_SAT": 600.0, "Total_SAT": 1200.0, "English_ACT": 35.0, "Math_ACT": 35.0}
LAG_SOURCES = list(TARGETS) + ["Campus_Dropout_2223", "Campus_Retention_2223"]
LAGS = (1, 2, 3)
LAST_VALID_YEAR = 2023
DEFAULT_ORIGINS = (2020, 2021, 2022, 2023)
TOLERANCE_SHARE_OF_RANGE = 0.05
KNN_GRID = (3, 5, 10, 20)
RF_LEAF_GRID = (1, 3, 5)
SEED = 42


def lag_values(df, col, k):
    """Value of `col` for the same campus k years earlier (NaN when that year is absent)."""
    series = df.groupby([COL_CAMPUS, COL_YEAR])[col].mean()
    idx = pd.MultiIndex.from_arrays([df[COL_CAMPUS], df[COL_YEAR] - k])
    return pd.Series(series.reindex(idx).to_numpy(), index=df.index)


def build_features(df):
    out = df.copy()
    lag_cols = []
    for col in LAG_SOURCES:
        if col not in out.columns:
            continue
        for k in LAGS:
            name = f"{col}_lag{k}"
            out[name] = lag_values(out, col, k)
            lag_cols.append(name)
    return out, ["year_norm"] + lag_cols


def repeat_check(df, cols):
    """Share of campus-years whose value equals the previous year's, by year."""
    rows = []
    for col in cols:
        prev = lag_values(df, col, 1)
        ok = df[col].notna() & prev.notna()
        same = (df[col] == prev)[ok].groupby(df[COL_YEAR][ok]).mean()
        for year, share in same.items():
            rows.append({"column": col, "year": int(year), "share_identical_to_prior_year": float(share), "n": int(ok[df[COL_YEAR] == year].sum())})
    return pd.DataFrame(rows)


def scale_metrics(y, pred, scale):
    y, pred = np.asarray(y, float), np.asarray(pred, float)
    err = pred - y
    ss_tot = float(((y - y.mean()) ** 2).sum())
    mae = float(np.abs(err).mean())
    return {
        "n": int(len(y)), "MAE": mae, "RMSE": float(np.sqrt((err ** 2).mean())),
        "R2": 1 - float((err ** 2).sum()) / ss_tot if ss_tot > 0 else np.nan,
        "MAE_pct_of_range": 100.0 * mae / scale,
        "acc_within_5pct_of_range": 100.0 * float((np.abs(err) <= TOLERANCE_SHARE_OF_RANGE * scale).mean()),
    }


def paired_bootstrap_diff(err_a, err_b, groups, n_boot=1000, seed=SEED):
    """Mean of err_a - err_b with a 95% campus-level bootstrap interval."""
    err_a, err_b = np.asarray(err_a, float), np.asarray(err_b, float)
    _, inv = np.unique(groups, return_inverse=True)
    sum_a, sum_b = np.bincount(inv, weights=err_a), np.bincount(inv, weights=err_b)
    cnt = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    n_groups = len(cnt)
    diffs = np.empty(n_boot)
    for i in range(n_boot):
        w = np.bincount(rng.integers(0, n_groups, n_groups), minlength=n_groups)
        diffs[i] = ((w * sum_a).sum() - (w * sum_b).sum()) / (w * cnt).sum()
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return float((sum_a.sum() - sum_b.sum()) / cnt.sum()), float(lo), float(hi)


def pipeline(model, scale):
    steps = [("impute", SimpleImputer(strategy="median", add_indicator=True))]
    if scale:
        steps.append(("scale", StandardScaler()))
    return Pipeline(steps + [("model", model)])


def make_models(k, leaf):
    models = {
        "linear": pipeline(LinearRegression(), True),
        "random_forest": pipeline(RandomForestRegressor(n_estimators=200, min_samples_leaf=leaf, random_state=SEED, n_jobs=-1), False),
        "knn_euclidean": pipeline(KNeighborsRegressor(n_neighbors=k, metric="euclidean", weights="distance"), True),
        "knn_cosine": pipeline(KNeighborsRegressor(n_neighbors=k, metric="cosine", weights="distance"), True),
    }
    if HAS_XGB:
        models["xgboost"] = pipeline(xgb.XGBRegressor(n_estimators=200, random_state=SEED, tree_method="approx"), False)
    return models


def tune(train, val, features, target, tune_enabled):
    """Pick KNN k and RF min_samples_leaf on the validation year (MAE)."""
    if not tune_enabled or val.empty or train.empty:
        return 5, 1
    Xtr, ytr, Xva, yva = train[features], train[target], val[features], val[target]

    def mae(model):
        return float(np.abs(model.fit(Xtr, ytr).predict(Xva) - yva).mean())

    best_k = min(KNN_GRID, key=lambda k: mae(pipeline(KNeighborsRegressor(n_neighbors=k, metric="euclidean", weights="distance"), True)))
    best_leaf = min(RF_LEAF_GRID, key=lambda leaf: mae(pipeline(
        RandomForestRegressor(n_estimators=100, min_samples_leaf=leaf, random_state=SEED, n_jobs=-1), False)))
    return best_k, best_leaf


def evaluate_origin(df, features, target, origin, n_boot, tune_enabled):
    scale = TARGETS[target]
    usable = df[df[target].notna() & (df[COL_YEAR] <= LAST_VALID_YEAR)]
    train_val = usable[usable[COL_YEAR] <= origin - 2]
    val = usable[usable[COL_YEAR] == origin - 1]
    fit = usable[usable[COL_YEAR] <= origin - 1]
    test = usable[(usable[COL_YEAR] == origin) & usable[f"{target}_lag1"].notna()]
    if len(test) < 20 or len(train_val) < 50:
        return [], []
    k, leaf = tune(train_val, val, features, target, tune_enabled)
    y = test[target].to_numpy()
    preds = {"persistence": test[f"{target}_lag1"].to_numpy()}
    campus_means = fit.groupby(COL_CAMPUS)[target].mean()
    preds["campus_mean"] = test[COL_CAMPUS].map(campus_means).fillna(fit[target].mean()).to_numpy()
    for name, model in make_models(k, leaf).items():
        preds[name] = model.fit(fit[features], fit[target]).predict(test[features])

    abs_err = {name: np.abs(p - y) for name, p in preds.items()}
    groups = test[COL_CAMPUS].to_numpy()
    new_share = float((test[target] != test[f"{target}_lag1"]).mean())
    base_mae = abs_err["persistence"].mean()
    rows, ci_rows = [], []
    for name, p in preds.items():
        m = scale_metrics(y, p, scale)
        rows.append({"origin": origin, "target": target, "model": name, "new_value_share": new_share,
                     "skill_vs_persistence": 1 - m["MAE"] / base_mae if base_mae > 0 else np.nan,
                     "knn_k": k if name.startswith("knn") else np.nan,
                     "rf_min_samples_leaf": leaf if name == "random_forest" else np.nan, **m})
    comparisons = [(name, "persistence") for name in preds if name != "persistence"]
    comparisons += [(a, "random_forest") for a in ("knn_euclidean", "knn_cosine") if a in preds]
    for a, b in comparisons:
        mean, lo, hi = paired_bootstrap_diff(abs_err[a], abs_err[b], groups, n_boot)
        ci_rows.append({"origin": origin, "target": target, "model_a": a, "model_b": b, "mae_diff_a_minus_b": mean,
                        "ci95_low": lo, "ci95_high": hi, "significant": bool(lo > 0 or hi < 0)})
    return rows, ci_rows


def main():
    parser = argparse.ArgumentParser(description="Scale-aware rolling-origin SAT/ACT forecasting evaluation")
    parser.add_argument("--origins", nargs="*", type=int, default=list(DEFAULT_ORIGINS))
    parser.add_argument("--n-boot", type=int, default=1000)
    parser.add_argument("--no-tune", action="store_true")
    args = parser.parse_args()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    print("Loading:", INPUT_PATH)
    df = pd.read_excel(INPUT_PATH, engine="openpyxl")
    for col in LAG_SOURCES:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=[COL_CAMPUS, COL_YEAR]).astype({COL_YEAR: int})
    df = df.groupby([COL_CAMPUS, COL_YEAR], as_index=False)[[c for c in LAG_SOURCES if c in df.columns]].mean()
    df["year_norm"] = df[COL_YEAR]
    df, features = build_features(df)

    repeats = repeat_check(df, [c for c in TARGETS if c in df.columns])
    print("Share of values identical to the prior year (SAT repeats in alternate years, ACT does not):")
    print(repeats.pivot(index="year", columns="column", values="share_identical_to_prior_year").round(2).to_string())

    metric_rows, ci_rows = [], []
    for target in [t for t in TARGETS if t in df.columns]:
        for origin in args.origins:
            m, c = evaluate_origin(df, features, target, origin, args.n_boot, not args.no_tune)
            metric_rows += m
            ci_rows += c
            print(f"  {target} origin {origin}: {len(m)} models")
    metrics = pd.DataFrame(metric_rows)
    cis = pd.DataFrame(ci_rows)

    models_only = metrics[~metrics["model"].isin(["persistence", "campus_mean"])]
    summary = (models_only.groupby(["target", "model"])
               .agg(mean_skill_vs_persistence=("skill_vs_persistence", "mean"), mean_MAE_pct_of_range=("MAE_pct_of_range", "mean"),
                    mean_acc_5pct=("acc_within_5pct_of_range", "mean"), mean_R2=("R2", "mean")).reset_index())
    print(metrics.pivot_table(index=["target", "origin"], columns="model", values="skill_vs_persistence").round(2).to_string())
    print(cis[cis["model_b"] == "persistence"].pivot_table(index=["target", "origin"], columns="model_a", values="significant", aggfunc="first").to_string())

    with pd.ExcelWriter(OUTPUT_PATH, engine="openpyxl") as writer:
        repeats.to_excel(writer, sheet_name="data_repeat_check", index=False)
        metrics.to_excel(writer, sheet_name="metrics_by_origin", index=False)
        summary.to_excel(writer, sheet_name="skill_summary", index=False)
        cis.to_excel(writer, sheet_name="bootstrap_ci", index=False)
        pd.DataFrame({"setting": ["origins", "n_boot", "tuned", "features", "last_valid_year", "tolerance_share_of_range"],
                      "value": [str(args.origins), args.n_boot, not args.no_tune, ", ".join(features), LAST_VALID_YEAR,
                                TOLERANCE_SHARE_OF_RANGE]}).to_excel(writer, sheet_name="config", index=False)
    print("Saved:", OUTPUT_PATH)


if __name__ == "__main__":
    main()
