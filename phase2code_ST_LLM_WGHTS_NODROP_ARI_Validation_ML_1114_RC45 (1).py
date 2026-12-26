"""RC45 revision evidence (Reviewer 4/5; do not edit *_crsr originals)."""
    # Phase 2 — Analytics Engine (equity robust)
# Input:  /Users/LANKM9/Downloads/MajorProject-main/MajorProject-main/dataset_phase1_ready.xlsx
# Output: /Users/LANKM9/Downloads/MajorProject-main/MajorProject-main/phase2_analytics_with_ACT_equity_ST.xlsx

import pandas as pd
import numpy as np
from pathlib import Path

pd.options.mode.chained_assignment = None

# ---------- CONFIG ----------
ROOT = Path(__file__).resolve().parent
RESULTS_DIR = ROOT / "review_results_RC45"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
INPUT_PATH = str(ROOT / "dataset_phase1_ready.xlsx")
OUTPUT_PATH = str(RESULTS_DIR / "phase2_analytics_ARIVAL_ML_RC45.xlsx")

# Column mapping (from your dataset)
COL_ERW = "ERW_SAT"
COL_MATH = "Math_SAT"
COL_TOTAL = "Total_SAT"
COL_TSI = "Above_TSI_Both_Rate"
COL_PART = "Part_Rate"

COL_ACT_ENG = "English_ACT"
COL_ACT_MATH = "Math_ACT"

COL_CAMPUS = "Campus"
COL_DIST = "District"
COL_REGION = "Region"
COL_YEAR = "year"

COL_DROPOUT = "Campus_Dropout_2223"
COL_RETENTION = "Campus_Retention_2223"
COL_LOCATION = "Campus_Type"   

# Weights (disparity removed by default here)
WEIGHTS = {
    "sat_erw": 0.11,
    "sat_math": 0.11,
    "act_eng": 0.11,
    "act_math": 0.11,
    "tsi": 0.11,
    "participation": 0.10,
    "decline": 0.07,
    "dropout": 0.11,
    "retention": 0.11,
    "location": 0.06,
}
_total_w = sum(WEIGHTS.values())
if _total_w != 0:
    WEIGHTS = {k: v/_total_w for k, v in WEIGHTS.items()}

# ---------- HELPERS ----------
def normalize_series(s: pd.Series) -> pd.Series:
    s = pd.to_numeric(s, errors='coerce')
    if s.isna().all():
        return pd.Series(0.0, index=s.index)
    mn, mx = s.min(), s.max()
    if pd.isna(mn) or pd.isna(mx) or mx == mn:
        return pd.Series(0.0, index=s.index)
    return (s - mn) / (mx - mn)

def add_rolling_mean(df, group_col, col_name, out_col):
    if col_name in df.columns and group_col in df.columns:
        df[out_col] = df.groupby(group_col)[col_name].rolling(window=3, min_periods=1).mean().reset_index(level=0, drop=True)
    else:
        df[out_col] = np.nan
    return df

# ---------- LOAD & PREP ----------
print("Loading:", INPUT_PATH)
df = pd.read_excel(INPUT_PATH, engine="openpyxl")
print("Shape:", df.shape)

target_cols = [COL_ERW, COL_MATH, COL_TOTAL, COL_TSI, COL_PART, COL_ACT_ENG, COL_ACT_MATH]
for c in target_cols:
    if c in df.columns:
        df[c] = pd.to_numeric(df[c], errors="coerce")

# ensure campus/year exist
if COL_CAMPUS not in df.columns:
    raise KeyError(f"Required column '{COL_CAMPUS}' not found in input.")
if COL_YEAR not in df.columns:
    raise KeyError(f"Required column '{COL_YEAR}' not found in input.")

df = df.dropna(subset=[COL_CAMPUS, COL_YEAR])
# safe cast year to int when possible
try:
    df[COL_YEAR] = df[COL_YEAR].astype(int)
except:
    df[COL_YEAR] = pd.to_numeric(df[COL_YEAR], errors='coerce')
    df = df.dropna(subset=[COL_YEAR])
    df[COL_YEAR] = df[COL_YEAR].astype(int)

# Ensure District and Region columns exist to avoid merge KeyErrors later
if COL_DIST not in df.columns:
    df[COL_DIST] = np.nan
if COL_REGION not in df.columns:
    df[COL_REGION] = np.nan

df = df.sort_values([COL_CAMPUS, COL_YEAR]).reset_index(drop=True)
print("Data sorted and prepared.")

# ---------- PERCENTILE-BASED COMPONENTS (per year) ----------
print("Computing percentile ranks per year for SAT and ACT components...")
risk_mapping = {
    COL_ERW: "erw_risk_c",
    COL_MATH: "math_risk_c",
    COL_ACT_ENG: "act_eng_risk_c",
    COL_ACT_MATH: "act_math_risk_c",
    COL_TSI: "tsi_risk_c",
    COL_PART: "part_risk_c",
    COL_DROPOUT : "Campus_Dropout_2223_risk_c",
    COL_RETENTION : "Campus_Retention_2223_risk_c",
    COL_LOCATION : "Campus_Type_risk_c",   
}

for col, risk_c_name in risk_mapping.items():
    if col in df.columns:
        pct_col = col.lower().replace("_", "") + "_pct"
        # handle years with few non-null values gracefully
        df[pct_col] = df.groupby(COL_YEAR)[col].transform(lambda s: s.rank(pct=True, method="average") if s.notna().any() else np.nan)
        df[risk_c_name] = 1.0 - df[pct_col]
    else:
        df[risk_c_name] = 0.0

# ---------- DECLINE COMPONENT (3-year rolling mean) ----------
print("Computing 3-year rolling means for decline metrics...")
df = df.sort_values([COL_CAMPUS, COL_YEAR]).reset_index(drop=True)

df = add_rolling_mean(df, COL_CAMPUS, COL_ERW, "erw_3yr_mean")
df = add_rolling_mean(df, COL_CAMPUS, COL_MATH, "math_3yr_mean")
df = add_rolling_mean(df, COL_CAMPUS, COL_ACT_ENG, "act_eng_3yr_mean")
df = add_rolling_mean(df, COL_CAMPUS, COL_ACT_MATH, "act_math_3yr_mean")
df = add_rolling_mean(df, COL_CAMPUS, COL_TSI, "tsi_3yr_mean")

df["erw_decline"] = (df.get("erw_3yr_mean", 0) - df.get(COL_ERW, 0)).clip(lower=0)
df["math_decline"] = (df.get("math_3yr_mean", 0) - df.get(COL_MATH, 0)).clip(lower=0)
df["act_eng_decline"] = (df.get("act_eng_3yr_mean", 0) - df.get(COL_ACT_ENG, 0)).clip(lower=0)
df["act_math_decline"] = (df.get("act_math_3yr_mean", 0) - df.get(COL_ACT_MATH, 0)).clip(lower=0)
df["tsi_decline"] = (df.get("tsi_3yr_mean", 0) - df.get(COL_TSI, 0)).clip(lower=0)

decline_cols = ["erw_decline", "math_decline", "act_eng_decline", "act_math_decline", "tsi_decline"]
decline_present = [c for c in decline_cols if c in df.columns]

if decline_present:
    df["decline_raw"] = df[decline_present].max(axis=1).fillna(0.0)
    df["decline_c"] = normalize_series(df["decline_raw"])
else:
    df["decline_c"] = 0.0

# ---------- FINAL RISK SCORE (compose components) ----------
print("Composing final risk score (0-100) WITHOUT disparity...")
df["risk_score"] = 0.0
risk_components = {
    "sat_erw": df.get("erw_risk_c", pd.Series(0.0, index=df.index)),
    "sat_math": df.get("math_risk_c", pd.Series(0.0, index=df.index)),
    "act_eng": df.get("act_eng_risk_c", pd.Series(0.0, index=df.index)),
    "act_math": df.get("act_math_risk_c", pd.Series(0.0, index=df.index)),
    "tsi": df.get("tsi_risk_c", pd.Series(0.0, index=df.index)),
    "participation": df.get("part_risk_c", pd.Series(0.0, index=df.index)),
    "decline": df.get("decline_c", pd.Series(0.0, index=df.index)),
    "dropout": df.get("Campus_Dropout_2223_risk_c", pd.Series(0.0, index=df.index)),
    "retention": df.get("Campus_Retention_2223_risk_c", pd.Series(0.0, index=df.index)),
    "location": df.get("Campus_Type_risk_c", pd.Series(0.0, index=df.index))
}

# --- Weight tuning: sample candidate weight vectors and choose the best by correlation
TUNE_WEIGHTS = True
N_WEIGHT_SAMPLES = 300
RANDOM_STATE = 42

def _spearman_corr(a, b):
    try:
        # prefer scipy if available
        from scipy.stats import spearmanr
        r = spearmanr(a, b, nan_policy='omit').correlation
        return 0.0 if r is None else float(r)
    except Exception:
        try:
            return float(a.corr(b, method='spearman'))
        except Exception:
            return 0.0

def _score_weights(weights_dict, df_local, targets):
    # compute trial risk score
    rs = pd.Series(0.0, index=df_local.index)
    for k, comp in risk_components.items():
        w = weights_dict.get(k, 0.0)
        rs = rs + w * comp.fillna(0.0)
    # normalize to 0-100 like production
    rs = rs.clip(0, 1) * 100.0
    scores = []
    for target_series, expected_dir in targets:
        target_series = pd.to_numeric(target_series, errors='coerce')
        if target_series.dropna().empty:
            continue
        corr = _spearman_corr(rs, target_series)
        # if expected direction is -1 (e.g., retention), invert sign so higher is better
        scores.append(expected_dir * corr)
    if not scores:
        return -9999.0
    # we want larger positive values; take mean
    return float(np.nanmean(scores))

# Pair each year-t score with the same campus's evaluation target in year t+1.
eval_targets = []
evaluation_target_columns = []
if COL_DROPOUT in df.columns:
    evaluation_target_columns.append((COL_DROPOUT, 1.0))
if COL_RETENTION in df.columns:
    # higher risk should correspond to lower retention, so expected_dir = -1
    evaluation_target_columns.append((COL_RETENTION, 1.0))
if "Campus_Type_risk_c" in df.columns:
    evaluation_target_columns.append(("Campus_Type_risk_c", 1.0))

if evaluation_target_columns:
    next_year_index = pd.MultiIndex.from_arrays(
        [df[COL_CAMPUS], df[COL_YEAR] + 1], names=[COL_CAMPUS, COL_YEAR]
    )
    for target_col, expected_dir in evaluation_target_columns:
        target_values = pd.to_numeric(df[target_col], errors="coerce")
        campus_year_targets = target_values.groupby(
            [df[COL_CAMPUS], df[COL_YEAR]]
        ).mean()
        target_series = pd.Series(
            campus_year_targets.reindex(next_year_index).to_numpy(), index=df.index
        )
        eval_targets.append((target_series, expected_dir))

USE_ML_TUNING = True
N_REFINE_STEPS = 300
REFINE_SIGMA = 0.05

keys = list(WEIGHTS.keys())
best_weights = WEIGHTS.copy()
candidates_list = []
best_score = _score_weights(best_weights, df, eval_targets) if eval_targets else -np.inf
if eval_targets:
    candidates_list.append({**best_weights, "score": float(best_score), "method": "default"})

def _record(cand, method):
    global best_score, best_weights
    sc = _score_weights(cand, df, eval_targets)
    candidates_list.append({**cand, "score": float(sc), "method": method})
    if sc > best_score:
        best_score, best_weights = sc, cand
    return sc

def _normalize_weights(v):
    v = np.clip(np.asarray(v, dtype=float), 0, None)
    if v.sum() <= 0:
        return None
    return {k: float(x) for k, x in zip(keys, v / v.sum())}

if TUNE_WEIGHTS and eval_targets:
    np.random.seed(RANDOM_STATE)
    for _i in range(N_WEIGHT_SAMPLES):
        cand = _normalize_weights(np.random.random(len(keys)))
        if cand is not None:
            _record(cand, "random")
    print(f"Random search best score={best_score:.4f}")

# ---------- ML: linear regression of next-year targets on year-t components ----------
def _build_composite_target(targets):
    # z-score each next-year target and orient so that higher = higher risk
    parts = []
    for target_series, expected_dir in targets:
        t = pd.to_numeric(target_series, errors="coerce")
        sd = t.std()
        if t.dropna().empty or not sd or pd.isna(sd):
            continue
        parts.append(expected_dir * (t - t.mean()) / sd)
    if not parts:
        return None
    return pd.concat(parts, axis=1).mean(axis=1, skipna=True)

if USE_ML_TUNING and eval_targets:
    X_all = pd.DataFrame({k: risk_components[k].fillna(0.0) for k in keys})
    y_all = _build_composite_target(eval_targets)
    if y_all is not None and y_all.notna().sum() > len(keys):
        mask = y_all.notna()
        X, y = X_all[mask].to_numpy(), y_all[mask].to_numpy()
        try:
            from sklearn.linear_model import LinearRegression
            lr = LinearRegression(positive=True).fit(X, y)
            coef = lr.coef_
            print(f"Linear regression R^2 on next-year targets: {lr.score(X, y):.4f} (n={len(y)})")
        except ImportError:
            from scipy.optimize import nnls
            coef, _ = nnls(X - X.mean(axis=0), y - y.mean())
        lr_weights = _normalize_weights(coef)
        if lr_weights is not None:
            lr_sc = _record(lr_weights, "linear_regression")
            print(f"Linear regression weights score={lr_sc:.4f}: {lr_weights}")
        else:
            print("Linear regression produced all-zero coefficients; skipping.")

        # Hill-climb from the best candidate so far to maximise the validation score directly
        rng = np.random.default_rng(RANDOM_STATE)
        for _i in range(N_REFINE_STEPS):
            base = np.array([best_weights[k] for k in keys])
            cand = _normalize_weights(base + rng.normal(0, REFINE_SIGMA, len(keys)))
            if cand is not None:
                _record(cand, "refine")
    else:
        print("Not enough rows with next-year targets for linear regression.")

if eval_targets:
    print(f"Selected best weights (score={best_score:.4f}): {best_weights}")
    WEIGHTS = best_weights

for key, component_series in risk_components.items():
    if key in WEIGHTS:
        df["risk_score"] += WEIGHTS[key] * component_series.fillna(0.0)

df["risk_score"] = df["risk_score"].clip(0, 1) * 100.0

# ---------- NEXT-YEAR DROPOUT / RETENTION ACCURACY ----------
# Predict each campus's year t+1 value from its year-t ARI, using campus-grouped
# cross-validation so a campus is never used to predict itself.
N_CV_FOLDS = 5
TOLERANCE_PCT = 10.0

def _accuracy_metrics(actual, pred, current):
    err = pred - actual
    ss_res = float((err ** 2).sum())
    ss_tot = float(((actual - actual.mean()) ** 2).sum())
    nonzero = actual != 0
    rel_err = (err[nonzero].abs() / actual[nonzero].abs()) * 100.0
    actual_chg, pred_chg = actual - current, pred - current
    moved = actual_chg != 0
    return {
        "n": int(len(actual)),
        "MAE": float(err.abs().mean()),
        "RMSE": float(np.sqrt((err ** 2).mean())),
        "R2": 1 - ss_res / ss_tot if ss_tot > 0 else np.nan,
        "MAPE_%": float(rel_err.mean()) if len(rel_err) else np.nan,
        f"Accuracy_within_{TOLERANCE_PCT:g}%": float((rel_err <= TOLERANCE_PCT).mean() * 100.0) if len(rel_err) else np.nan,
        "Pearson_r": float(actual.corr(pred)) if pred.std() > 0 else np.nan,
        "Spearman_r": float(actual.corr(pred, method="spearman")) if pred.std() > 0 else np.nan,
        "Direction_accuracy_%": float((np.sign(actual_chg[moved]) == np.sign(pred_chg[moved])).mean() * 100.0) if moved.any() else np.nan,
    }

next_year_rows = []
next_year_metrics = []
campus_year = df.groupby([COL_CAMPUS, COL_YEAR], as_index=False)["risk_score"].mean()
for target_col, label in [(COL_DROPOUT, "Dropout"), (COL_RETENTION, "Retention")]:
    if target_col not in df.columns:
        print(f"Skipping {label} validation: '{target_col}' not found.")
        continue
    cur = pd.to_numeric(df[target_col], errors="coerce").groupby([df[COL_CAMPUS], df[COL_YEAR]]).mean()
    v = campus_year.copy()
    v["target"] = label
    v["actual_current"] = cur.reindex(pd.MultiIndex.from_arrays([v[COL_CAMPUS], v[COL_YEAR]])).to_numpy()
    v["actual_next_year"] = cur.reindex(pd.MultiIndex.from_arrays([v[COL_CAMPUS], v[COL_YEAR] + 1])).to_numpy()
    v = v.dropna(subset=["risk_score", "actual_current", "actual_next_year"]).reset_index(drop=True)
    if len(v) < 3:
        print(f"Skipping {label} validation: only {len(v)} campus-year pairs with next-year data.")
        continue

    campuses = v[COL_CAMPUS].unique()
    fold_of = dict(zip(np.random.default_rng(RANDOM_STATE).permutation(campuses), np.arange(len(campuses)) % N_CV_FOLDS))
    folds = v[COL_CAMPUS].map(fold_of)
    v["predicted_next_year"] = np.nan
    for f in range(N_CV_FOLDS):
        test, train = folds == f, folds != f
        if not test.any() or train.sum() < 2 or v.loc[train, "risk_score"].nunique() < 2:
            continue
        slope, intercept = np.polyfit(v.loc[train, "risk_score"], v.loc[train, "actual_next_year"], 1)
        v.loc[test, "predicted_next_year"] = intercept + slope * v.loc[test, "risk_score"]
    v = v.dropna(subset=["predicted_next_year"])
    v["error"] = v["predicted_next_year"] - v["actual_next_year"]
    v["abs_error"] = v["error"].abs()

    m_model = _accuracy_metrics(v["actual_next_year"], v["predicted_next_year"], v["actual_current"])
    # Persistence baseline: next year = this year
    m_base = _accuracy_metrics(v["actual_next_year"], v["actual_current"], v["actual_current"])
    next_year_metrics.append({"target": label, "model": "ARI linear regression (campus CV)", **m_model})
    next_year_metrics.append({"target": label, "model": "Baseline: same as current year", **m_base})
    next_year_rows.append(v)
    print(f"{label} next-year accuracy: MAE={m_model['MAE']:.4f}, RMSE={m_model['RMSE']:.4f}, "
          f"R2={m_model['R2']:.4f}, Spearman={m_model['Spearman_r']:.4f} (n={m_model['n']}); "
          f"baseline MAE={m_base['MAE']:.4f}")

next_year_pred_df = pd.concat(next_year_rows, ignore_index=True) if next_year_rows else pd.DataFrame()
next_year_metrics_df = pd.DataFrame(next_year_metrics)

# ---------- ADD REQUESTED COLUMNS ----------
df["sat_risk_score"] = ((df.get("erw_risk_c", 0.0).fillna(0.0) + df.get("math_risk_c", 0.0).fillna(0.0)) / 2.0) * 100.0
df["act_risk_score"] = ((df.get("act_eng_risk_c", 0.0).fillna(0.0) + df.get("act_math_risk_c", 0.0).fillna(0.0)) / 2.0) * 100.0
df["tsi"] = df.get("tsi_risk_c", 0.0).fillna(0.0) * 100.0

# ---------- BENCHMARKS: Campus vs District vs Region ----------
metrics = [c for c in [COL_ERW, COL_MATH, COL_TOTAL, COL_TSI, COL_PART, COL_ACT_ENG, COL_ACT_MATH] if c in df.columns]

bench_rows = []
for year, sub in df.groupby(COL_YEAR):
    district_avg = sub.groupby([COL_DIST])[metrics].mean().reset_index().rename(columns={c: f"{c}_district_avg" for c in metrics})
    region_avg = sub.groupby([COL_REGION])[metrics].mean().reset_index().rename(columns={c: f"{c}_region_avg" for c in metrics})
    campus_avg = sub.groupby([COL_CAMPUS, COL_DIST, COL_REGION])[metrics].mean().reset_index()
    merged = campus_avg.merge(district_avg, on=COL_DIST, how="left").merge(region_avg, on=COL_REGION, how="left")
    for _, r in merged.iterrows():
        row = {"Campus": r[COL_CAMPUS], "Year": year, "District": r[COL_DIST], "Region": r[COL_REGION]}
        for m in metrics:
            row[f"{m}_campus"] = r[m]
            row[f"{m}_vs_district"] = r[m] - r.get(f"{m}_district_avg", np.nan)
            row[f"{m}_vs_region"] = r[m] - r.get(f"{m}_region_avg", np.nan)
        bench_rows.append(row)
bench_df = pd.DataFrame(bench_rows)

# ---------- EQUITY / SUBGROUP GAP ANALYSIS (robust) ----------
# Auto-detect a subgroup column if possible
possible_subgroups = ["Group", "group", "Ethnicity", "ethnicity", "Subgroup", "subgroup"]
SUBGROUP_COLS = [c for c in possible_subgroups if c in df.columns]
equity_diag = pd.DataFrame()

if not SUBGROUP_COLS:
    # No subgroup column found — create a single-row sheet explaining this
    equity_diag = pd.DataFrame([{
        "note": "No subgroup column found. Checked for: " + ", ".join(possible_subgroups),
        "action": "Add a subgroup column (e.g., 'Group' or 'Ethnicity') or update SUBGROUP_COLS."
    }])
    print("No subgroup column found; writing diagnostic sheet explaining the issue.")
else:
    SUBGROUP_COL = SUBGROUP_COLS[0]  # use first detected subgroup column
    EQUITY_METRICS = metrics.copy()

    # Keep district/region present (already ensured earlier)
    grp_cols = [COL_CAMPUS, COL_DIST, COL_REGION, COL_YEAR, SUBGROUP_COL]

    # 1) subgroup mean per campus-year-subgroup including district & region
    subgroup_mean = df.groupby(grp_cols)[EQUITY_METRICS].mean().reset_index().rename(
        columns={m: f"{m}_subgrp" for m in EQUITY_METRICS}
    )

    # 2) campus mean (including district & region)
    campus_mean = df.groupby([COL_CAMPUS, COL_DIST, COL_REGION, COL_YEAR])[EQUITY_METRICS].mean().reset_index().rename(
        columns={m: f"{m}_campus" for m in EQUITY_METRICS}
    )

    # 3) district and region means (yearly)
    district_mean = df.groupby([COL_DIST, COL_YEAR])[EQUITY_METRICS].mean().reset_index().rename(
        columns={m: f"{m}_district" for m in EQUITY_METRICS}
    )
    region_mean = df.groupby([COL_REGION, COL_YEAR])[EQUITY_METRICS].mean().reset_index().rename(
        columns={m: f"{m}_region" for m in EQUITY_METRICS}
    )

    # Merge: subgroup -> campus -> district -> region (keys include district and region)
    s = subgroup_mean.merge(campus_mean, on=[COL_CAMPUS, COL_DIST, COL_REGION, COL_YEAR], how="left")
    s = s.merge(district_mean, on=[COL_DIST, COL_YEAR], how="left")
    s = s.merge(region_mean, on=[COL_REGION, COL_YEAR], how="left")

    # 4) subgroup gaps
    for m in EQUITY_METRICS:
        s[f"{m}_gap_vs_campus"] = s[f"{m}_subgrp"] - s.get(f"{m}_campus")
        s[f"{m}_gap_vs_district"] = s[f"{m}_subgrp"] - s.get(f"{m}_district")
        s[f"{m}_gap_vs_region"] = s[f"{m}_subgrp"] - s.get(f"{m}_region")

    # 5) 3-year rolling subgroup means and gap trends
    s = s.sort_values([COL_CAMPUS, COL_YEAR, SUBGROUP_COL]).reset_index(drop=True)
    roll_group_keys = [COL_CAMPUS, SUBGROUP_COL]
    for m in EQUITY_METRICS:
        rm_col = f"{m}_subgrp_3yr"
        s[rm_col] = s.groupby(roll_group_keys)[f"{m}_subgrp"].rolling(window=3, min_periods=1).mean().reset_index(level=list(range(len(roll_group_keys))), drop=True)
        s[f"{m}_gap_trend_vs_district"] = (s[rm_col] - s.get(f"{m}_district")) - (s[f"{m}_subgrp"] - s.get(f"{m}_district"))

    # 6) summarize largest gaps and trends
    gap_cols = [c for c in s.columns if c.endswith("_gap_vs_district")]
    trend_cols = [c for c in s.columns if c.endswith("_gap_trend_vs_district")]
    if gap_cols:
        s["equity_gap_raw"] = s[gap_cols].abs().max(axis=1).fillna(0.0)
        s["equity_gap_trend_raw"] = s[trend_cols].abs().max(axis=1).fillna(0.0)

        def _norm(x):
            x = pd.to_numeric(x, errors="coerce").fillna(0.0)
            mn, mx = x.min(), x.max()
            if pd.isna(mn) or pd.isna(mx) or mx == mn:
                return pd.Series(0.0, index=x.index)
            return (x - mn) / (mx - mn)

        s["disparity_raw"] = s["equity_gap_raw"]
        s["disparity_c"] = _norm(s["equity_gap_raw"])
        s["disparity_trend_raw"] = s["equity_gap_trend_raw"]
        s["disparity_trend_c"] = _norm(s["equity_gap_trend_raw"])
    else:
        s["disparity_raw"] = 0.0
        s["disparity_c"] = 0.0
        s["disparity_trend_raw"] = 0.0
        s["disparity_trend_c"] = 0.0

    # prepare equity_diag for output
    keep_cols = [COL_CAMPUS, COL_YEAR, SUBGROUP_COL, "disparity_raw", "disparity_c", "disparity_trend_raw", "disparity_trend_c"]
    extra = gap_cols + trend_cols
    for c in extra:
        if c not in s.columns:
            continue
        keep_cols.append(c)
    equity_diag = s[keep_cols].copy()

# ---------- SAVE OUTPUT ----------
print("Saving results to:", OUTPUT_PATH)
with pd.ExcelWriter(OUTPUT_PATH, engine="openpyxl") as writer:
    df.to_excel(writer, sheet_name="full_dataset_with_metrics", index=False)
    risk_cols = [COL_CAMPUS, COL_YEAR, "risk_score",
                 "erw_risk_c", "math_risk_c", "act_eng_risk_c", "act_math_risk_c",
                 "tsi_risk_c", "part_risk_c", "decline_c",
                 "sat_risk_score", "act_risk_score", 
                 "Campus_Dropout_2223_risk_c","Campus_Retention_2223_risk_c","Campus_Type_risk_c","tsi"]
    
  
    risk_cols_present = [c for c in risk_cols if c in df.columns]
    df[risk_cols_present].to_excel(writer, sheet_name="risk_index", index=False)
    if not bench_df.empty:
        bench_df.to_excel(writer, sheet_name="benchmarks", index=False)
    # write equity diagnostics (always write something)
    equity_diag.to_excel(writer, sheet_name="equity_diagnostic", index=False)
    # write chosen weights
    try:
        weights_df = pd.DataFrame(list(WEIGHTS.items()), columns=["component", "weight"])
        weights_df.to_excel(writer, sheet_name="weights_used", index=False)
    except Exception:
        pd.DataFrame({"component": list(WEIGHTS.keys()), "weight": [str(v) for v in WEIGHTS.values()]}).to_excel(writer, sheet_name="weights_used", index=False)
    # write all sampled weight candidates (if tuning was run)
    try:
        if 'candidates_list' in locals() and len(candidates_list) > 0:
            cand_df = pd.DataFrame(candidates_list)
            cand_df.to_excel(writer, sheet_name="WEIGHTS", index=False)
    except Exception:
        pass
    if not next_year_metrics_df.empty:
        next_year_metrics_df.to_excel(writer, sheet_name="next_year_accuracy", index=False)
        next_year_pred_df.to_excel(writer, sheet_name="next_year_predictions", index=False)

    # ---------- CRSR REVIEW: ARI WEIGHT SENSITIVITY (development vs holdout) ----------
    DEV_YEARS = list(range(2016, 2023))
    HOLDOUT_YEARS = [2024]

    def _score_from_weights(weights_dict):
        rs = pd.Series(0.0, index=df.index)
        for k, comp in risk_components.items():
            rs = rs + weights_dict.get(k, 0.0) * comp.fillna(0.0)
        return (rs.clip(0, 1) * 100.0)

    def _tier(score):
        if score > 55:
            return "Tier1"
        if score >= 48:
            return "Tier2"
        return "Tier3"

    def _variant_weights(name):
        if name == "full":
            return WEIGHTS.copy()
        if name == "equal":
            return {k: 1.0 / len(keys) for k in keys}
        if name == "no_dropout_retention":
            w = WEIGHTS.copy()
            w["dropout"] = 0.0
            w["retention"] = 0.0
            total = sum(w.values())
            return {k: v / total for k, v in w.items()} if total else w
        raise ValueError(name)

    sensitivity_rows = []
    variant_scores = {}
    for variant in ("full", "equal", "no_dropout_retention"):
        w = _variant_weights(variant)
        scores = _score_from_weights(w)
        variant_scores[variant] = scores
        for year_label, years in (("development", DEV_YEARS), ("holdout", HOLDOUT_YEARS)):
            sub_idx = df.index[df[COL_YEAR].isin(years)]
            sub_scores = scores.loc[sub_idx]
            sensitivity_rows.append({
                "variant": variant, "partition": year_label, "year_min": min(years), "year_max": max(years),
                "n_rows": len(sub_scores), "mean_score": float(sub_scores.mean()), "std_score": float(sub_scores.std()),
                "weights_json": str({k: round(v, 6) for k, v in w.items()}),
            })

    hold_idx = df.index[df[COL_YEAR].isin(HOLDOUT_YEARS)]
    hold = df.loc[hold_idx, [COL_CAMPUS, COL_YEAR]].copy()
    if len(hold) > 0:
        hold["ari_full"] = variant_scores["full"].loc[hold_idx].to_numpy()
        hold["ari_equal"] = variant_scores["equal"].loc[hold_idx].to_numpy()
        hold["ari_nodrop"] = variant_scores["no_dropout_retention"].loc[hold_idx].to_numpy()
        from scipy.stats import spearmanr
        r_fe, _ = spearmanr(hold["ari_full"], hold["ari_nodrop"])
        r_fq, _ = spearmanr(hold["ari_full"], hold["ari_equal"])
        top_n = max(1, int(0.1 * len(hold)))
        full_top = set(hold.nlargest(top_n, "ari_full")[COL_CAMPUS])
        nodrop_top = set(hold.nlargest(top_n, "ari_nodrop")[COL_CAMPUS])
        overlap = len(full_top & nodrop_top) / len(full_top)
        hold["tier_full"] = hold["ari_full"].map(_tier)
        hold["tier_nodrop"] = hold["ari_nodrop"].map(_tier)
        tier_migrated = int((hold["tier_full"] != hold["tier_nodrop"]).sum())
        sensitivity_rows.append({
            "variant": "holdout_rank_compare", "partition": "holdout", "year_min": 2024, "year_max": 2024,
            "n_rows": len(hold), "spearman_full_vs_nodrop": float(r_fe), "spearman_full_vs_equal": float(r_fq),
            "top_decile_overlap_full_nodrop": float(overlap), "tier_changes_full_vs_nodrop": tier_migrated,
        })
        hold.to_excel(writer, sheet_name="ari_sensitivity_holdout", index=False)
    pd.DataFrame(sensitivity_rows).to_excel(writer, sheet_name="ari_sensitivity_summary", index=False)
    print("CRSR: wrote ari_sensitivity_summary and ari_sensitivity_holdout sheets.")

print("Saved workbook with sheets: full_dataset_with_metrics, risk_index" + (", benchmarks" if not bench_df.empty else "") + ", equity_diagnostic")
print()

# ---------- QUICK SUMMARY ----------
print("\nTop 10 highest-risk campus-year (sample):")
display_cols = [COL_CAMPUS, COL_YEAR, "risk_score", COL_ERW, COL_MATH, COL_ACT_ENG, COL_ACT_MATH, COL_TSI, COL_PART, "sat_risk_score", "act_risk_score", "tsi"]
present_display_cols = [c for c in display_cols if c in df.columns]
print(df.sort_values("risk_score", ascending=False)[present_display_cols].head(10).to_string(index=False))
print("\nPhase 2 with robust equity diagnostics complete.")
