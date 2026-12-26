"""RC45 revision evidence (Reviewer 4/5; do not edit *_crsr originals)."""
import os
from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from sklearn.neighbors import KNeighborsRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
import joblib
import warnings
warnings.filterwarnings("ignore")

# Try to import xgboost and tensorflow; if not installed, XGBoost/LSTM parts will be skipped with info.
try:
    import xgboost as xgb
    HAS_XGB = True
except Exception:
    HAS_XGB = False

# ---------- PATHS ----------
ROOT = Path(__file__).resolve().parent
RESULTS_DIR = ROOT / "review_results_RC45"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
INPUT = str(ROOT / "dataset_phase1_ready.xlsx")
OUTPUT = str(RESULTS_DIR / "phase3_predictions_ST_LLM_SIM_WGHTS_ST_RC45.xlsx")
MODEL_DIR = RESULTS_DIR / "phase3_models_ST_LLM_SIM_WGHTS_ST_crsr"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

# ---------- SETTINGS ----------
LAG_YEARS = [1, 2, 3]   # create 1-,2-,3-year lags
RANDOM_STATE = 42

# ---------- YEAR-BASED SPLIT ----------
TRAIN_YEARS = list(range(2016, 2022))   # 2016–2021
VAL_YEAR    = 2022
TEST_YEAR   = 2023

# Targets to predict (ONLY SAT & ACT subjects now)
TARGET_CANDIDATES = [
    ("ERW_SAT", "sat_erw"),
    ("Math_SAT", "sat_math"),
    ("English_ACT", "act_eng"),
    ("Math_ACT", "act_math"),
    ("Total_SAT", "sat_total"),
    ("TSI_readiness", "tsi_ready"),
    ("Campus_Dropout_2223", "dropout"),
    ("Campus_Retention_2223", "retention"),
    ("Campus_Type", "location"),
]

# Evaluation helpers
def adj_r2_score(y_true, y_pred, p):
    """Adjusted R2: p = number of predictors (features)"""
    r2 = r2_score(y_true, y_pred)
    n = len(y_true)
    if n - p - 1 == 0:
        return r2
    return 1 - (1 - r2) * (n - 1) / (n - p - 1)

# ----- NEW: accuracy helpers -----
def pct_within_abs(y_true, y_pred, abs_tol):
    """Percent of predictions within ±abs_tol units of actual."""
    y_true = np.array(y_true, dtype=float)
    y_pred = np.array(y_pred, dtype=float)
    valid = ~np.isnan(y_true)
    if valid.sum() == 0:
        return np.nan
    return (np.abs(y_true[valid] - y_pred[valid]) <= abs_tol).sum() / valid.sum() * 100.0

def pct_within_pct(y_true, y_pred, pct_tol=5.0):
    """Percentage of predictions within ±pct_tol percent of actuals."""
    y_true = np.array(y_true, dtype=float)
    y_pred = np.array(y_pred, dtype=float)
    eps = 1e-8
    denom = np.where(np.abs(y_true) < eps, np.nan, np.abs(y_true))
    rel_err = np.abs(y_true - y_pred) / denom * 100.0
    valid = ~np.isnan(rel_err)
    if valid.sum() == 0:
        return np.nan
    return (rel_err[valid] <= pct_tol).sum() / valid.sum() * 100.0

# ---------- LOAD ----------
print("Loading data:", INPUT)
df = pd.read_excel(INPUT, engine="openpyxl")
print("Shape:", df.shape)

# Ensure year & campus exist
if "year" not in df.columns or "Campus" not in df.columns:
    raise ValueError("Columns 'year' and 'Campus' are required in the dataset.")

# sort and ensure proper types
df = df.sort_values(["Campus", "year"]).reset_index(drop=True)
df["year"] = df["year"].astype(int)

# ---------- LAG FEATURE CREATION ----------
# For each numeric metric (selected targets) create lagged features per campus
lag_cols = []
for col in [c for c, _ in TARGET_CANDIDATES if c in df.columns]:
    for lag in LAG_YEARS:
        newcol = f"{col}_lag{lag}"
        df[newcol] = df.groupby("Campus")[col].shift(lag)
        lag_cols.append(newcol)

# Additional features: year (as numeric)
df["year_norm"] = df["year"]  # can be scaled later

latest_year = df["year"].max()
print("Latest data year:", latest_year)

# Build base features list
base_features = ["year_norm"] + lag_cols

# Replace infinite / very large values
df.replace([np.inf, -np.inf], np.nan, inplace=True)

predictions_list = []
metrics_list = []
weights_list = []

# For each target that exists, build dataset and train models
for target_col, target_short in TARGET_CANDIDATES:
    if target_col not in df.columns:
        print(f"Skipping target {target_col} (not present).")
        continue
    print("\n---- Modeling target:", target_col, "----")
    features = [f for f in base_features if f in df.columns]
    if len([f for f in features if "_lag" in f]) == 0:
        print("  No lag features available — skipping target.")
        continue

    model_df = df[features + [target_col, "Campus", "year"]].copy()
    model_df = model_df[~model_df[target_col].isna()]
    model_df = model_df.dropna(subset=[c for c in features if "_lag" in c], how='all').reset_index(drop=True)
    if model_df.shape[0] < 50:
        print("  Not enough rows for reliable modeling (rows:", model_df.shape[0], ") — still proceeding but results may be unstable.")

    train_df = model_df[model_df["year"].isin(TRAIN_YEARS)].copy()
    val_df   = model_df[model_df["year"] == VAL_YEAR].copy()
    test_df  = model_df[model_df["year"] == TEST_YEAR].copy()
    print(f"  Split sizes -> Train ({TRAIN_YEARS[0]}-{TRAIN_YEARS[-1]}): {len(train_df)}, "
          f"Val ({VAL_YEAR}): {len(val_df)}, Test ({TEST_YEAR}): {len(test_df)}")
    if val_df.shape[0] == 0:
        print(f"  WARNING: No rows for validation year {VAL_YEAR}.")
    if test_df.shape[0] == 0:
        print(f"  WARNING: No rows for test year {TEST_YEAR}.")

    X_train = train_df[features].fillna(0.0)
    y_train = train_df[target_col].astype(float).fillna(0.0)
    X_val   = val_df[features].fillna(0.0)
    y_val   = val_df[target_col].astype(float).fillna(0.0)
    X_test  = test_df[features].fillna(0.0)
    y_test  = test_df[target_col].astype(float).fillna(0.0)

    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_val_scaled   = scaler.transform(X_val)
    X_test_scaled  = scaler.transform(X_test)
    joblib.dump(scaler, MODEL_DIR / f"{target_short}_scaler.pkl")

        # CRSR: target-specific accuracy tolerances (exam scales differ)
    TOL_BY_TARGET = {
        "ERW_SAT": 20.0, "Math_SAT": 20.0, "Total_SAT": 20.0,
        "English_ACT": 1.0, "Math_ACT": 1.0,
    }
    abs_tol = TOL_BY_TARGET.get(target_col, 20.0)
    abs_tol_legacy = 20.0  # uniform band retained for comparison

    # Helper to compute and print metrics for a given set
    def _eval(tag, y_true, y_pred, model_name, abs_tol):
        mae  = mean_absolute_error(y_true, y_pred)
        rmse = np.sqrt(mean_squared_error(y_true, y_pred))
        r2   = r2_score(y_true, y_pred)
        ar2  = adj_r2_score(y_true, y_pred, p=X_train.shape[1])
        acc  = pct_within_abs(y_true, y_pred, abs_tol)
        print(f"  {model_name} [{tag}] -> MAE: {mae:.3f}, RMSE: {rmse:.3f}, R2: {r2:.3f}, AdjR2: {ar2:.3f}, accuracy% (±{abs_tol}): {acc if not np.isnan(acc) else 'NA'}")
        return mae, rmse, r2, ar2, acc

    # ---------- MODEL 1: LINEAR REGRESSION ----------
    lr = LinearRegression()
    lr.fit(X_train_scaled, y_train)
    # Validation
    y_valpred_lr = lr.predict(X_val_scaled)
    mae_lr_v, rmse_lr_v, r2_lr_v, adjr2_lr_v, accuracy_lr_v = _eval("Val", y_val, y_valpred_lr, "LinearRegression", abs_tol)
    # Test
    y_pred_lr = lr.predict(X_test_scaled)
    mae_lr, rmse_lr, r2_lr, adjr2_lr, accuracy_lr = _eval("Test", y_test, y_pred_lr, "LinearRegression", abs_tol)
    print(lr.weights_ if hasattr(lr, "weights_") else lr.coef_)
    
    features = [f for f in features if f in df.columns]
    # Print feature + coefficient
    print("Feature coefficients for Linear Regression:")
    for feat, coef in zip(features, lr.coef_):
        print(f"  {feat}: {coef:.4f}")

    joblib.dump(lr, MODEL_DIR / f"{target_short}_linearreg.joblib")

    # ---------- MODEL 2: RANDOM FOREST ----------
    rf = RandomForestRegressor(n_estimators=200, random_state=RANDOM_STATE, n_jobs=-1)
    rf.fit(X_train.fillna(0.0), y_train)
    # Validation
    y_valpred_rf = rf.predict(X_val.fillna(0.0))
    mae_rf_v, rmse_rf_v, r2_rf_v, adjr2_rf_v, accuracy_rf_v = _eval("Val", y_val, y_valpred_rf, "RandomForest", abs_tol)
    # Test
    y_pred_rf = rf.predict(X_test.fillna(0.0))
    mae_rf, rmse_rf, r2_rf, adjr2_rf, accuracy_rf = _eval("Test", y_test, y_pred_rf, "RandomForest", abs_tol)
    joblib.dump(rf, MODEL_DIR / f"{target_short}_rf.joblib")

    # ---------- MODEL 3: XGBOOST ----------
    if HAS_XGB:
        xgbr = xgb.XGBRegressor(n_estimators=200, random_state=RANDOM_STATE, tree_method='approx')
        xgbr.fit(X_train.fillna(0.0), y_train)
        # Validation
        y_valpred_xgb = xgbr.predict(X_val.fillna(0.0))
        mae_xgb_v, rmse_xgb_v, r2_xgb_v, adjr2_xgb_v, accuracy_xgb_v = _eval("Val", y_val, y_valpred_xgb, "XGBoost", abs_tol)
        # Test
        y_pred_xgb = xgbr.predict(X_test.fillna(0.0))
        mae_xgb, rmse_xgb, r2_xgb, adjr2_xgb, accuracy_xgb = _eval("Test", y_test, y_pred_xgb, "XGBoost", abs_tol)
        xgbr.save_model(str(MODEL_DIR / f"{target_short}_xgb.model"))
    else:
        print("  XGBoost not installed — skipping XGBoost for this target.")
        y_pred_xgb = y_valpred_xgb = None
        mae_xgb = rmse_xgb = r2_xgb = adjr2_xgb = accuracy_xgb = None
        mae_xgb_v = rmse_xgb_v = r2_xgb_v = adjr2_xgb_v = accuracy_xgb_v = None

    
    # ---------- KNN MODELS USING SIMILARITY MEASURES ----------
    # KNN with Cosine (cosine distance = 1 - cosine similarity). Use distance weighting so
    # closer (more similar) neighbors have greater influence (inverse distance).
    knn_cos = KNeighborsRegressor(n_neighbors=5, metric='cosine', weights='distance')
    knn_cos.fit(X_train_scaled, y_train)
    # Validation
    y_valpred_knn_cos = knn_cos.predict(X_val_scaled)
    mae_knn_cos_v, rmse_knn_cos_v, r2_knn_cos_v, adjr2_knn_cos_v, accuracy_knn_cos_v = _eval("Val", y_val, y_valpred_knn_cos, "KNN_Cosine", abs_tol)
    # Test
    y_pred_knn_cos = knn_cos.predict(X_test_scaled)
    mae_knn_cos, rmse_knn_cos, r2_knn_cos, adjr2_knn_cos, accuracy_knn_cos = _eval("Test", y_test, y_pred_knn_cos, "KNN_Cosine", abs_tol)
    joblib.dump(knn_cos, MODEL_DIR / f"{target_short}_knn_cos.joblib")

    # KNN with Euclidean distance. Use weights='distance' so the predictor uses inverse distance.
    knn_euc = KNeighborsRegressor(n_neighbors=5, metric='euclidean', weights='distance')
    knn_euc.fit(X_train_scaled, y_train)
    # Validation
    y_valpred_knn_euc = knn_euc.predict(X_val_scaled)
    mae_knn_euc_v, rmse_knn_euc_v, r2_knn_euc_v, adjr2_knn_euc_v, accuracy_knn_euc_v = _eval("Val", y_val, y_valpred_knn_euc, "KNN_Euclidean", abs_tol)
    # Test
    y_pred_knn_euc = knn_euc.predict(X_test_scaled)
    mae_knn_euc, rmse_knn_euc, r2_knn_euc, adjr2_knn_euc, accuracy_knn_euc = _eval("Test", y_test, y_pred_knn_euc, "KNN_Euclidean", abs_tol)
    joblib.dump(knn_euc, MODEL_DIR / f"{target_short}_knn_euc.joblib")

    # KNN with Jaccard distance (1 - Jaccard similarity). Jaccard expects binary data; wrap in try/except.
    try:
        knn_jac = KNeighborsRegressor(n_neighbors=5, metric='jaccard', weights='distance')
        knn_jac.fit(X_train_scaled, y_train)
        # Validation
        y_valpred_knn_jac = knn_jac.predict(X_val_scaled)
        mae_knn_jac_v, rmse_knn_jac_v, r2_knn_jac_v, adjr2_knn_jac_v, accuracy_knn_jac_v = _eval("Val", y_val, y_valpred_knn_jac, "KNN_Jaccard", abs_tol)
        # Test
        y_pred_knn_jac = knn_jac.predict(X_test_scaled)
        mae_knn_jac, rmse_knn_jac, r2_knn_jac, adjr2_knn_jac, accuracy_knn_jac = _eval("Test", y_test, y_pred_knn_jac, "KNN_Jaccard", abs_tol)
        joblib.dump(knn_jac, MODEL_DIR / f"{target_short}_knn_jac.joblib")
    except Exception as e:
        print(f"  KNN Jaccard failed: {e} — skipping.")
        y_pred_knn_jac = y_valpred_knn_jac = None
        mae_knn_jac = rmse_knn_jac = r2_knn_jac = adjr2_knn_jac = accuracy_knn_jac = None
        mae_knn_jac_v = rmse_knn_jac_v = r2_knn_jac_v = adjr2_knn_jac_v = accuracy_knn_jac_v = None


    # ---------- AGGREGATE PREDICTIONS FRAME (Validation) ----------
    val_preds_df = val_df[["Campus", "year"] + features].copy().reset_index(drop=True)
    val_preds_df["actual"] = y_val.values
    val_preds_df["pred_lr"] = y_valpred_lr
    val_preds_df["pred_rf"] = y_valpred_rf
    val_preds_df["pred_xgb"] = y_valpred_xgb if HAS_XGB else np.nan
    val_preds_df["pred_knn_cos"] = y_valpred_knn_cos
    val_preds_df["pred_knn_euc"] = y_valpred_knn_euc
    val_preds_df["pred_knn_jac"] = y_valpred_knn_jac if y_valpred_knn_jac is not None else np.nan
    val_preds_df[target_col] = target_col
    val_preds_df["split"] = "val"
    predictions_list.append((f"{target_col}_val", val_preds_df))

    # ---------- AGGREGATE PREDICTIONS FRAME (Test) ----------
    preds_df = test_df[["Campus", "year"] + features].copy().reset_index(drop=True)
    preds_df["actual"] = y_test.values
    preds_df["pred_lr"] = y_pred_lr
    preds_df["pred_rf"] = y_pred_rf
    preds_df["pred_xgb"] = y_pred_xgb if HAS_XGB else np.nan
    preds_df["pred_knn_cos"] = y_pred_knn_cos
    preds_df["pred_knn_euc"] = y_pred_knn_euc
    preds_df["pred_knn_jac"] = y_pred_knn_jac if y_pred_knn_jac is not None else np.nan
    preds_df[target_col] = target_col
    preds_df["split"] = "test"
    predictions_list.append((f"{target_col}_test", preds_df))

    # ---------- CRSR BASELINES on identical test rows ----------
    baseline_rows = []
    if len(test_df) > 0:
        lag1_col = f"{target_col}_lag1"
        if lag1_col in test_df.columns:
            y_persist = test_df[lag1_col].astype(float).fillna(test_df[target_col].astype(float))
        else:
            y_persist = train_df.groupby("Campus")[target_col].mean().reindex(test_df["Campus"]).to_numpy()
        mae_p, rmse_p, r2_p, _, acc_p = _eval("Test", y_test, y_persist, "Baseline_persistence", abs_tol)
        acc_p_legacy = pct_within_abs(y_test, y_persist, abs_tol_legacy)
        baseline_rows.append({"target": target_col, "model": "Baseline_persistence", "split": "test",
                              "MAE": mae_p, "RMSE": rmse_p, "R2": r2_p, "AdjR2": np.nan,
                              "accuracy_pct": acc_p, "accuracy_legacy_pm20": acc_p_legacy})

        campus_means = train_df.groupby("Campus")[target_col].mean()
        y_cmean = test_df["Campus"].map(campus_means).astype(float).fillna(train_df[target_col].mean()).to_numpy()
        mae_c, rmse_c, r2_c, _, acc_c = _eval("Test", y_test, y_cmean, "Baseline_campus_mean", abs_tol)
        acc_c_legacy = pct_within_abs(y_test, y_cmean, abs_tol_legacy)
        baseline_rows.append({"target": target_col, "model": "Baseline_campus_mean", "split": "test",
                              "MAE": mae_c, "RMSE": rmse_c, "R2": r2_c, "AdjR2": np.nan,
                              "accuracy_pct": acc_c, "accuracy_legacy_pm20": acc_c_legacy})

        rng = np.random.default_rng(RANDOM_STATE)
        campuses = test_df["Campus"].unique()
        boot_diffs = []
        for _ in range(200):
            sample_camps = rng.choice(campuses, size=len(campuses), replace=True)
            sampled = test_df[test_df["Campus"].isin(sample_camps)]
            if len(sampled) < 5:
                continue
            idx = sampled.index
            pos = test_df.index.get_indexer(idx)
            mae_k = mean_absolute_error(y_test.loc[idx], y_pred_knn_euc[pos])
            mae_r = mean_absolute_error(y_test.loc[idx], y_pred_rf[pos])
            boot_diffs.append(mae_k - mae_r)
        if boot_diffs:
            ci_low, ci_high = np.percentile(boot_diffs, [2.5, 97.5])
            baseline_rows.append({"target": target_col, "model": "Bootstrap_MAE_diff_KNN_euc_minus_RF", "split": "test",
                                  "MAE": float(np.mean(boot_diffs)), "RMSE": np.nan, "R2": np.nan, "AdjR2": np.nan,
                                  "accuracy_pct": np.nan, "ci95_low": float(ci_low), "ci95_high": float(ci_high)})

    metrics_list.extend(baseline_rows)

    # ---------- METRICS (include accuracy) — Validation + Test ----------
    for split_tag, metrics_vals in [("val", [
            ("LinearRegression", mae_lr_v, rmse_lr_v, r2_lr_v, adjr2_lr_v, accuracy_lr_v),
            ("RandomForest", mae_rf_v, rmse_rf_v, r2_rf_v, adjr2_rf_v, accuracy_rf_v),
            ("KNN_Cosine", mae_knn_cos_v, rmse_knn_cos_v, r2_knn_cos_v, adjr2_knn_cos_v, accuracy_knn_cos_v),
            ("KNN_Euclidean", mae_knn_euc_v, rmse_knn_euc_v, r2_knn_euc_v, adjr2_knn_euc_v, accuracy_knn_euc_v),
        ]), ("test", [
            ("LinearRegression", mae_lr, rmse_lr, r2_lr, adjr2_lr, accuracy_lr),
            ("RandomForest", mae_rf, rmse_rf, r2_rf, adjr2_rf, accuracy_rf),
            ("KNN_Cosine", mae_knn_cos, rmse_knn_cos, r2_knn_cos, adjr2_knn_cos, accuracy_knn_cos),
            ("KNN_Euclidean", mae_knn_euc, rmse_knn_euc, r2_knn_euc, adjr2_knn_euc, accuracy_knn_euc),
        ])]:
        for m_name, m_mae, m_rmse, m_r2, m_ar2, m_acc in metrics_vals:
            y_true = y_val if split_tag == "val" else y_test
            y_pred_map = {
                "LinearRegression": y_valpred_lr if split_tag == "val" else y_pred_lr,
                "RandomForest": y_valpred_rf if split_tag == "val" else y_pred_rf,
                "KNN_Cosine": y_valpred_knn_cos if split_tag == "val" else y_pred_knn_cos,
                "KNN_Euclidean": y_valpred_knn_euc if split_tag == "val" else y_pred_knn_euc,
            }
            y_hat = y_pred_map[m_name]
            metrics_list.append({
                "target": target_col, "model": m_name, "split": split_tag,
                "MAE": m_mae, "RMSE": m_rmse, "R2": m_r2, "AdjR2": m_ar2,
                "accuracy_pct": m_acc, "accuracy_legacy_pm20": float(pct_within_abs(y_true, y_hat, 20.0)),
                "abs_tol_used": abs_tol,
            })
    if HAS_XGB:
        metrics_list.append({
            "target": target_col, "model": "XGBoost", "split": "val",
            "MAE": mae_xgb_v, "RMSE": rmse_xgb_v, "R2": r2_xgb_v, "AdjR2": adjr2_xgb_v,
            "accuracy_pct": accuracy_xgb_v
        })
        metrics_list.append({
            "target": target_col, "model": "XGBoost", "split": "test",
            "MAE": mae_xgb, "RMSE": rmse_xgb, "R2": r2_xgb, "AdjR2": adjr2_xgb,
            "accuracy_pct": accuracy_xgb
        })
    if y_pred_knn_jac is not None:
        metrics_list.append({
            "target": target_col, "model": "KNN_Jaccard", "split": "val",
            "MAE": mae_knn_jac_v, "RMSE": rmse_knn_jac_v, "R2": r2_knn_jac_v, "AdjR2": adjr2_knn_jac_v,
            "accuracy_pct": accuracy_knn_jac_v
        })
        metrics_list.append({
            "target": target_col, "model": "KNN_Jaccard", "split": "test",
            "MAE": mae_knn_jac, "RMSE": rmse_knn_jac, "R2": r2_knn_jac, "AdjR2": adjr2_knn_jac,
            "accuracy_pct": accuracy_knn_jac
        })
    # Collect feature-level weights / importances for this target and models
    try:
        for i, feat in enumerate(features):
            rec = {"target": target_col, "feature": feat}
            # Linear regression coefficients
            try:
                rec["LinearRegression"] = float(lr.coef_[i]) if hasattr(lr, "coef_") and len(lr.coef_) > i else np.nan
            except Exception:
                rec["LinearRegression"] = np.nan
            # RandomForest feature importances
            try:
                rec["RandomForest"] = float(rf.feature_importances_[i]) if hasattr(rf, "feature_importances_") and len(rf.feature_importances_) > i else np.nan
            except Exception:
                rec["RandomForest"] = np.nan
            # XGBoost feature importances (if available)
            if HAS_XGB:
                try:
                    rec["XGBoost"] = float(xgbr.feature_importances_[i]) if hasattr(xgbr, "feature_importances_") and len(xgbr.feature_importances_) > i else np.nan
                except Exception:
                    rec["XGBoost"] = np.nan
            else:
                rec["XGBoost"] = np.nan
            weights_list.append(rec)
    except Exception as e:
        print(f"  Could not collect feature weights for {target_col}: {e}")
  
# ---------- SAVE PREDICTIONS & METRICS ----------
with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
    df.to_excel(writer, sheet_name="full_dataset", index=False)
    for target, preds in predictions_list:
        safe_name = f"preds_{target}".replace("/", "_").replace(" ", "_")
        preds.to_excel(writer, sheet_name=safe_name, index=False)
    # Write collected model weights/importances
    weights_df = pd.DataFrame(weights_list)
    if not weights_df.empty:
        try:
            weights_df.to_excel(writer, sheet_name="model_weights", index=False)
        except Exception:
            # ensure strings if any problematic types
            weights_df.astype(str).to_excel(writer, sheet_name="model_weights", index=False)
    metrics_df = pd.DataFrame(metrics_list)
    metrics_df.to_excel(writer, sheet_name="metrics_summary", index=False)

print("\nSaved predictions and metrics to:", OUTPUT)
print("Model artifacts folder:", MODEL_DIR)
print("Phase 3 modeling complete.")

# -------------------------
# Display results in tabular (console) format
# -------------------------
try:
    print("\n=== Metrics summary (console table) ===")
    metrics_df = pd.DataFrame(metrics_list)
    if not metrics_df.empty:
        # print full metrics table
        print(metrics_df.to_string(index=False))
    else:
        print("No metrics available.")

    print("\n=== Predictions sample per target ===")
    for target, preds in predictions_list:
        print(f"\n-- Target: {target} --")
        # choose a sensible set of columns to display if available
        display_cols = []
        for c in ["Campus", "year", "actual", "pred_lr", "pred_rf", "pred_xgb"]:
            if c in preds.columns:
                display_cols.append(c)
        if len(display_cols) == 0:
            # fallback to first 8 columns
            display_cols = preds.columns[:8].tolist()
        # print up to 10 rows
        try:
            print(preds[display_cols].head(10).to_string(index=False))
        except Exception:
            print(preds.head(10).to_string(index=False))
except Exception as e:
    print(f"Could not display tabular output: {e}")
