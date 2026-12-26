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
from sklearn.inspection import permutation_importance
import joblib
import warnings
import re
warnings.filterwarnings("ignore")

# Try to import xgboost and tensorflow; if not installed, XGBoost/LSTM parts will be skipped with info.
try:
    import xgboost as xgb
    HAS_XGB = True
except Exception:
    HAS_XGB = False

# ---------- PATHS ----------
INPUT = os.getenv(
    "PHASE3_INPUT",
    "/Users/LANKM9/Downloads/MajorProject-main/MajorProject-main/phase2_analytics_with_ACT_equity_ST_ARIVAL_ML3.xlsx",
)
OUTPUT = os.getenv(
    "PHASE3_OUTPUT",
    "/Users/LANKM9/Downloads/MajorProject-main/MajorProject-main/phase3_predictions_ST_LLM_SIM_WGHTS_ST_FEATURE_IMP2.xlsx",
)
MODEL_DIR = Path(os.getenv(
    "PHASE3_MODEL_DIR",
    "/Users/LANKM9/Downloads/MajorProject-main/MajorProject-main/phase3_models_ST_LLM_SIM_WGHTS_ST_FEATURE_IMP2",
))
GROUP_FILTER = os.getenv("PHASE3_GROUP")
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

if GROUP_FILTER is not None:
    if "Group" not in df.columns:
        raise ValueError("PHASE3_GROUP was supplied, but the input has no 'Group' column.")
    group_values = df["Group"].astype(str).str.strip()
    df = df[group_values == GROUP_FILTER.strip()].copy()
    if df.empty:
        raise ValueError(f"No rows found for Group={GROUP_FILTER!r}.")
    print(f"Filtered to Group={GROUP_FILTER!r}; shape: {df.shape}")

# Ensure year & campus exist
if "year" not in df.columns or "Campus" not in df.columns:
    raise ValueError("Columns 'year' and 'Campus' are required in the dataset.")

# sort and ensure proper types
df = df.sort_values(["Campus", "year"]).reset_index(drop=True)
df["year"] = df["year"].astype(int)

# ---------- LOCATION GROUPS ----------
# Campus_Type may be stored as a numeric code (for example, 201 or 2.0)
# or as text. The first digit identifies the four requested groups.
LOCATION_GROUP_MAP = {
    "1": "City",
    "2": "Suburban",
    "3": "Town",
    "4": "Rural",
}

def _location_group(value):
    if pd.isna(value):
        return np.nan
    match = re.search(r"\d", str(value).strip())
    return LOCATION_GROUP_MAP.get(match.group(0), np.nan) if match else np.nan

if "Campus_Type" in df.columns:
    df["location_group"] = df["Campus_Type"].map(_location_group)
else:
    df["location_group"] = np.nan

print("Location-group counts:")
print(df["location_group"].value_counts(dropna=False).to_string())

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
feature_importance_list = []   # consolidated feature importance across ALL models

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

    # All remaining targets are score targets => absolute tolerance for accuracy
    abs_tol = 20.0  # ±20 points for SAT/ACT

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
            metrics_list.append({
                "target": target_col, "model": m_name, "split": split_tag,
                "MAE": m_mae, "RMSE": m_rmse, "R2": m_r2, "AdjR2": m_ar2,
                "accuracy_pct": m_acc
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

"""     # ---------- FEATURE IMPORTANCE (all models, unified table) ----------
    print(f"  Computing feature importance for {target_col} ...")

    # --- Models with built-in importance ---
    # LinearRegression: absolute value of standardized coefficients
    lr_abs_coef = np.abs(lr.coef_)
    lr_imp_norm = lr_abs_coef / lr_abs_coef.sum() if lr_abs_coef.sum() > 0 else lr_abs_coef

    # RandomForest: Gini importance (built-in)
    rf_imp = rf.feature_importances_

    # XGBoost: built-in gain importance
    xgb_imp = xgbr.feature_importances_ if HAS_XGB else np.full(len(features), np.nan)

    # --- KNN models: permutation importance on validation set ---
    def _perm_imp(model, X, y):
        Return normalised permutation importance array.
        try:
            result = permutation_importance(model, X, y, n_repeats=10,
                                           random_state=RANDOM_STATE, scoring='neg_mean_absolute_error')
            imp = result.importances_mean
            imp = np.clip(imp, 0, None)  # set negatives to 0
            total = imp.sum()
            return imp / total if total > 0 else imp
        except Exception as ex:
            print(f"    Permutation importance failed: {ex}")
            return np.full(len(features), np.nan)

    knn_cos_imp = _perm_imp(knn_cos, X_val_scaled, y_val)
    knn_euc_imp = _perm_imp(knn_euc, X_val_scaled, y_val)
    if y_pred_knn_jac is not None:
        knn_jac_imp = _perm_imp(knn_jac, X_val_scaled, y_val)
    else:
        knn_jac_imp = np.full(len(features), np.nan)

    for i, feat in enumerate(features):
        feature_importance_list.append({
            "target": target_col,
            "feature": feat,
            "LR_coef": lr.coef_[i] if len(lr.coef_) > i else np.nan,
            "LR_importance": lr_imp_norm[i],
            "RF_importance": rf_imp[i],
            "XGB_importance": xgb_imp[i] if not np.isnan(xgb_imp[i]) else np.nan,
            "KNN_Cosine_importance": knn_cos_imp[i],
            "KNN_Euclidean_importance": knn_euc_imp[i],
            "KNN_Jaccard_importance": knn_jac_imp[i],
        })
   """
# ---------- GROUP-WISE MODELS ----------
# Train an independent set of models for each location group. The original
# all-campus models above are retained; these models are additional outputs.
group_predictions_list = []
group_metrics_list = []
group_feature_importance_list = []

def _group_metric(y_true, y_pred, p):
    if len(y_true) == 0:
        return {"MAE": np.nan, "RMSE": np.nan, "R2": np.nan, "AdjR2": np.nan}
    result = {
        "MAE": mean_absolute_error(y_true, y_pred),
        "RMSE": np.sqrt(mean_squared_error(y_true, y_pred)),
        "R2": r2_score(y_true, y_pred) if len(y_true) > 1 else np.nan,
        "AdjR2": np.nan,
    }
    if len(y_true) - p - 1 > 0 and not np.isnan(result["R2"]):
        result["AdjR2"] = 1 - (1 - result["R2"]) * (len(y_true) - 1) / (len(y_true) - p - 1)
    return result

for group_name in ["City", "Suburban", "Town", "Rural"]:
    group_df = df[df["location_group"] == group_name].copy()
    if group_df.empty:
        print(f"No rows found for location group {group_name}; skipping.")
        continue
    group_model_dir = MODEL_DIR / group_name.lower()
    group_model_dir.mkdir(parents=True, exist_ok=True)
    print(f"\n===== Group-wise modeling: {group_name} ({len(group_df)} rows) =====")

    for target_col, target_short in TARGET_CANDIDATES:
        if target_col not in group_df.columns:
            continue
        model_df = group_df[base_features + [target_col, "Campus", "year"]].copy()
        model_df[target_col] = pd.to_numeric(model_df[target_col], errors="coerce")
        model_df = model_df[model_df[target_col].notna()]
        model_df = model_df.dropna(
            subset=[c for c in base_features if "_lag" in c], how="all"
        ).reset_index(drop=True)
        train_df = model_df[model_df["year"].isin(TRAIN_YEARS)]
        val_df = model_df[model_df["year"] == VAL_YEAR]
        test_df = model_df[model_df["year"] == TEST_YEAR]
        if train_df.empty or train_df[target_col].nunique(dropna=True) < 2:
            print(f"  {target_col}: insufficient training variation; skipping.")
            continue

        X_train = train_df[base_features].fillna(0.0)
        y_train = train_df[target_col].astype(float)
        X_val = val_df[base_features].fillna(0.0)
        y_val = val_df[target_col].astype(float)
        X_test = test_df[base_features].fillna(0.0)
        y_test = test_df[target_col].astype(float)
        scaler = StandardScaler().fit(X_train)
        X_train_scaled = scaler.transform(X_train)
        X_val_scaled = scaler.transform(X_val)
        X_test_scaled = scaler.transform(X_test)
        joblib.dump(scaler, group_model_dir / f"{target_short}_scaler.pkl")

        models = {
            "LinearRegression": (LinearRegression(), True),
            "RandomForest": (RandomForestRegressor(
                n_estimators=200, random_state=RANDOM_STATE, n_jobs=-1
            ), False),
            "KNN_Cosine": (KNeighborsRegressor(
                n_neighbors=min(5, len(X_train)), metric="cosine", weights="distance"
            ), True),
            "KNN_Euclidean": (KNeighborsRegressor(
                n_neighbors=min(5, len(X_train)), metric="euclidean", weights="distance"
            ), True),
        }
        if HAS_XGB:
            models["XGBoost"] = (xgb.XGBRegressor(
                n_estimators=200, random_state=RANDOM_STATE, tree_method="approx"
            ), False)

        for model_name, (model, scaled) in models.items():
            fit_train = X_train_scaled if scaled else X_train
            fit_val = X_val_scaled if scaled else X_val
            fit_test = X_test_scaled if scaled else X_test
            try:
                model.fit(fit_train, y_train)
                val_pred = model.predict(fit_val) if len(val_df) else np.array([])
                test_pred = model.predict(fit_test) if len(test_df) else np.array([])
                for split_name, actual, predicted in [
                    ("val", y_val, val_pred), ("test", y_test, test_pred)
                ]:
                    metric = _group_metric(actual, predicted, X_train.shape[1])
                    group_metrics_list.append({
                        "location_group": group_name,
                        "target": target_col,
                        "model": model_name,
                        "split": split_name,
                        **metric,
                        "accuracy_pct": pct_within_abs(actual, predicted, 20.0)
                        if len(actual) else np.nan,
                    })
                for split_name, source, actual, predicted in [
                    ("val", val_df, y_val, val_pred),
                    ("test", test_df, y_test, test_pred),
                ]:
                    if len(source):
                        out = source[["Campus", "year"]].copy().reset_index(drop=True)
                        out["location_group"] = group_name
                        out["target"] = target_col
                        out["model"] = model_name
                        out["actual"] = actual.to_numpy()
                        out["prediction"] = predicted
                        out["split"] = split_name
                        group_predictions_list.append(out)
                joblib.dump(model, group_model_dir / f"{target_short}_{model_name.lower()}.joblib")
                if hasattr(model, "feature_importances_"):
                    for feature, importance in zip(base_features, model.feature_importances_):
                        group_feature_importance_list.append({
                            "location_group": group_name,
                            "target": target_col,
                            "model": model_name,
                            "feature": feature,
                            "importance": importance,
                        })
            except Exception as exc:
                print(f"  {group_name}/{target_col}/{model_name} failed: {exc}")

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
    group_metrics_df = pd.DataFrame(group_metrics_list)
    group_metrics_df.to_excel(writer, sheet_name="group_metrics", index=False)
    group_predictions_df = pd.concat(group_predictions_list, ignore_index=True) if group_predictions_list else pd.DataFrame()
    if not group_predictions_df.empty:
        group_predictions_df.to_excel(writer, sheet_name="group_predictions", index=False)
    group_fi_df = pd.DataFrame(group_feature_importance_list)
    if not group_fi_df.empty:
        group_fi_df.to_excel(writer, sheet_name="group_feature_importance", index=False)
    # Write feature importance table
    fi_df = pd.DataFrame(feature_importance_list)
    if not fi_df.empty:
        fi_df.to_excel(writer, sheet_name="feature_importance", index=False)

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

# -------------------------
# Feature Importance – consolidated table per target
# -------------------------
try:
    fi_df = pd.DataFrame(feature_importance_list)
    if not fi_df.empty:
        imp_cols = [c for c in fi_df.columns if c.endswith("_importance") or c == "LR_coef"]
        for tgt in fi_df["target"].unique():
            subset = fi_df[fi_df["target"] == tgt][["feature"] + imp_cols].copy()
            # Sort by RF importance (usually the most informative)
            sort_col = "RF_importance" if "RF_importance" in subset.columns else imp_cols[0]
            subset = subset.sort_values(sort_col, ascending=False)
            print(f"\n=== Feature Importance: {tgt} ===")
            print(subset.to_string(index=False, float_format="{:.6f}".format))
    else:
        print("\nNo feature importance data collected.")
except Exception as e:
    print(f"Could not display feature importance table: {e}")
