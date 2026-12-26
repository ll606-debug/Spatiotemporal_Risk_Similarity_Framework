"""
Similarity measure evaluation v2 (reviewer response, Comment 3)
===============================================================
Compares the original Equation (3) with a normalized version, a version with a trajectory
(temporal) term, and established alternatives on a common peer-benchmark task. It does not
replace the existing similarity scripts.

Task, for each test year T and outcome y (ACT mean; SAT mean only in years with new SAT values)
-----------------------------------------------------------------------------------------------
Peers are chosen for every campus using information up to year T-1 only. Each method's K peers
are then used to predict the campus's year-T outcome in two ways:
  level : mean of the peers' year-T outcomes
  delta : the campus's own year T-1 value plus the mean of the peers' T-1 -> T changes
The delta prediction is compared with persistence (same as last year); skill = 1 - MAE/MAE_persistence.

Methods
-------
Context only (no outcome history):
  eq3_original        0.30 loc + 0.35 dropout + 0.35 retention, raw (1 - |diff|) terms, locale
                      "match" when numeric codes differ by < 5 (as in the existing script)
  eq3_normalized      same weights; dropout/retention terms are exp(-(diff/sd)^2), location is
                      1 / 0.5 / 0 for same code / same first digit / other
  gower_context       Gower distance on dropout, retention (range scaled) and campus type (exact match)
  family_mean         all other campuses in the same first-digit campus-type family
  random_same_family  random peers from the same family (expected error over repeated draws)
  random_all          random peers from all campuses
Trajectory aware (also use the outcome's last three years):
  eq3_norm_traj       equal weights on location, dropout, retention and a trajectory term
  euclid_z_traj       Euclidean distance on z-scored dropout, retention and trajectory
  cosine_z_traj       cosine similarity on the same vector

Input : dataset_phase1_ready.xlsx
Output: review_results_similarity_v2/similarity_eval_v2.xlsx

Usage
-----
    python similarity_eval_v2.py
    python similarity_eval_v2.py --origins 2022 2023 --k 10 --n-boot 300
"""

import argparse
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

from phase3_eval_v2 import paired_bootstrap_diff

ROOT = Path(__file__).resolve().parent
INPUT_PATH = ROOT / "dataset_phase1_ready.xlsx"
RESULTS_DIR = ROOT / "review_results_similarity_v2"
OUTPUT_PATH = RESULTS_DIR / "similarity_eval_v2.xlsx"

COL_CAMPUS, COL_YEAR, COL_TYPE = "Campus", "year", "Campus_Type"
LOCATION_COLS = ["Campus_Type", "NCES_Campus_Type"]
DROPOUT_COLS = ["Campus_Dropout_2122", "Campus_Dropout_2223"]
RETENTION_COL = "Campus_Retention_2223"
WANTED = set(LOCATION_COLS + DROPOUT_COLS + [RETENTION_COL, COL_CAMPUS, COL_YEAR,
                                             "English_ACT", "Math_ACT", "ERW_SAT", "Math_SAT"])
DEFAULT_ORIGINS = (2020, 2021, 2022, 2023)
SAT_ORIGINS = (2020, 2022)   # SAT values repeat the prior year in the other test years
TRAJ_YEARS = 3
SEED = 42
ORIGINAL_WEIGHTS = (0.30, 0.35, 0.35)
CONTEXT_METHODS = ["eq3_original", "eq3_normalized", "gower_context", "family_mean", "random_same_family", "random_all"]
TRAJ_METHODS = ["eq3_norm_traj", "euclid_z_traj", "cosine_z_traj"]


def type_family(code):
    return np.nan if pd.isna(code) else float(str(int(code))[0])


def zscore(x):
    x = np.asarray(x, float)
    sd = np.nanstd(x)
    return (x - np.nanmean(x)) / sd if sd > 0 else np.zeros_like(x)


def positive_or_one(value):
    """Scale used as a divisor: the value when it is finite and positive, otherwise 1."""
    return float(value) if np.isfinite(value) and value > 0 else 1.0


def outcome_table(df):
    """Campus x year table of ACT mean and SAT mean (both parts must be present)."""
    out = df[[COL_CAMPUS, COL_YEAR]].copy()
    out["ACT_mean"] = df[["English_ACT", "Math_ACT"]].mean(axis=1, skipna=False)
    out["SAT_mean"] = df[["ERW_SAT", "Math_SAT"]].mean(axis=1, skipna=False)
    return out


def prepare(df, outcomes, origin, outcome):
    """Aligned arrays for campuses with the outcome in years T-1 and T and context features at T-1."""
    wide = outcomes.pivot(index=COL_CAMPUS, columns=COL_YEAR, values=outcome)
    if origin not in wide.columns or origin - 1 not in wide.columns:
        return None
    ctx = df[df[COL_YEAR] == origin - 1].set_index(COL_CAMPUS)
    keep = wide.index[wide[origin].notna() & wide[origin - 1].notna()].intersection(ctx.index)
    if len(keep) < 30:
        return None
    ctx = ctx.loc[keep]
    drop_cols = [c for c in DROPOUT_COLS if c in ctx.columns]
    traj_years = [origin - k for k in range(TRAJ_YEARS, 0, -1)]
    traj = np.column_stack([zscore(wide[y].reindex(keep)) if y in wide.columns else np.full(len(keep), np.nan)
                            for y in traj_years])
    loc_cols = [c for c in LOCATION_COLS if c in ctx.columns and ctx[c].notna().any()]
    return {
        "campus": np.asarray(keep),
        "y_now": wide.loc[keep, origin].to_numpy(float),
        "y_prev": wide.loc[keep, origin - 1].to_numpy(float),
        "dropout": ctx[drop_cols].mean(axis=1).to_numpy(float) if drop_cols else np.full(len(keep), np.nan),
        "retention": ctx[RETENTION_COL].to_numpy(float) if RETENTION_COL in ctx.columns else np.full(len(keep), np.nan),
        "loc_codes": [ctx[c].to_numpy(float) for c in loc_cols],
        "type_code": ctx[COL_TYPE].to_numpy(float) if COL_TYPE in ctx.columns else np.full(len(keep), np.nan),
        "traj": traj,
    }


def pairwise_abs(x):
    return np.abs(x[:, None] - x[None, :])


def fill_neutral(m):
    """Replace missing pair values by the median of the observed ones (neutral similarity)."""
    m = m.copy()
    bad = ~np.isfinite(m)
    if bad.any() and (~bad).any():
        m[bad] = np.median(m[~bad])
    return m


def components(p):
    drop_sd = positive_or_one(np.nanstd(p["dropout"]))
    ret_sd = positive_or_one(np.nanstd(p["retention"]))
    fam = np.array([type_family(c) for c in p["type_code"]])
    same_code = (p["type_code"][:, None] == p["type_code"][None, :]).astype(float)
    same_fam = (fam[:, None] == fam[None, :]).astype(float)
    loc_matches = [(pairwise_abs(c) < 5).astype(float) for c in p["loc_codes"]]
    d_traj = np.sqrt(np.nanmean((p["traj"][:, None, :] - p["traj"][None, :, :]) ** 2, axis=2))
    off = d_traj[~np.eye(len(d_traj), dtype=bool)]
    bw = positive_or_one(np.median(off[np.isfinite(off)])) if np.isfinite(off).any() else 1.0
    comp = {
        "orig_loc": np.mean(loc_matches, axis=0) if loc_matches else np.zeros_like(same_code),
        "orig_drop": 1.0 - pairwise_abs(p["dropout"]),
        "orig_ret": 1.0 - pairwise_abs(p["retention"]),
        "norm_loc": same_code + 0.5 * (same_fam - same_code),
        "norm_drop": np.exp(-(pairwise_abs(p["dropout"]) / drop_sd) ** 2),
        "norm_ret": np.exp(-(pairwise_abs(p["retention"]) / ret_sd) ** 2),
        "traj": np.exp(-(d_traj / bw) ** 2),
        "family": same_fam,
    }
    comp = {k: fill_neutral(v) for k, v in comp.items()}
    dr = positive_or_one(np.nanmax(p["dropout"]) - np.nanmin(p["dropout"]))
    rr = positive_or_one(np.nanmax(p["retention"]) - np.nanmin(p["retention"]))
    gower = (np.nan_to_num(pairwise_abs(p["dropout"]) / dr, nan=0.5) + np.nan_to_num(pairwise_abs(p["retention"]) / rr, nan=0.5)
             + (1.0 - same_code)) / 3.0
    comp["gower_sim"] = 1.0 - gower
    vec = np.column_stack([np.nan_to_num(zscore(p["dropout"])), np.nan_to_num(zscore(p["retention"])), np.nan_to_num(p["traj"])])
    comp["vec"] = vec
    return comp


def top_k(sim, k):
    s = np.where(np.isfinite(sim), sim, -np.inf).copy()
    np.fill_diagonal(s, -np.inf)
    return np.argpartition(-s, k - 1, axis=1)[:, :k]


def cosine_matrix(vec):
    norm = np.linalg.norm(vec, axis=1, keepdims=True)
    unit = vec / np.where(norm == 0, 1.0, norm)
    return unit @ unit.T


def euclid_similarity(vec):
    return -cdist(vec, vec)


def method_similarities(c, weights=ORIGINAL_WEIGHTS):
    w_l, w_d, w_r = weights
    return {
        "eq3_original": w_l * c["orig_loc"] + w_d * c["orig_drop"] + w_r * c["orig_ret"],
        "eq3_normalized": w_l * c["norm_loc"] + w_d * c["norm_drop"] + w_r * c["norm_ret"],
        "gower_context": c["gower_sim"],
        "eq3_norm_traj": 0.25 * (c["norm_loc"] + c["norm_drop"] + c["norm_ret"] + c["traj"]),
        "euclid_z_traj": euclid_similarity(c["vec"]),
        "cosine_z_traj": cosine_matrix(c["vec"]),
    }


def peer_errors(p, idx):
    """Per-campus absolute errors of the level and delta predictions from peer index matrix `idx`."""
    delta = p["y_now"] - p["y_prev"]
    level = np.abs(p["y_now"][idx].mean(axis=1) - p["y_now"])
    change = np.abs(p["y_prev"] + delta[idx].mean(axis=1) - p["y_now"])
    return level, change


def random_peer_errors(p, pool_mask_fn, k, draws, rng):
    n = len(p["y_now"])
    lvl, chg = np.zeros(n), np.zeros(n)
    delta = p["y_now"] - p["y_prev"]
    for i in range(n):
        pool = np.flatnonzero(pool_mask_fn(i))
        pool = pool[pool != i]
        if len(pool) == 0:
            lvl[i] = chg[i] = np.nan
            continue
        for _ in range(draws):
            pick = rng.choice(pool, size=min(k, len(pool)), replace=False)
            lvl[i] += abs(p["y_now"][pick].mean() - p["y_now"][i])
            chg[i] += abs(p["y_prev"][i] + delta[pick].mean() - p["y_now"][i])
    return lvl / draws, chg / draws


def family_errors(p, c):
    fam = c["family"] > 0
    delta = p["y_now"] - p["y_prev"]
    n_peers = fam.sum(axis=1) - 1
    ok = n_peers > 0
    mean_now = (fam @ p["y_now"] - p["y_now"]) / np.where(ok, n_peers, 1)
    mean_delta = (fam @ delta - delta) / np.where(ok, n_peers, 1)
    level = np.where(ok, np.abs(mean_now - p["y_now"]), np.nan)
    change = np.where(ok, np.abs(p["y_prev"] + mean_delta - p["y_now"]), np.nan)
    return level, change


def evaluate_methods(p, k, draws=10, seed=SEED, weights=ORIGINAL_WEIGHTS):
    """Return {method: (level_abs_err, delta_abs_err)} for one origin/outcome, plus persistence."""
    c = components(p)
    rng = np.random.default_rng(seed)
    results = {name: peer_errors(p, top_k(sim, k)) for name, sim in method_similarities(c, weights).items()}
    results["family_mean"] = family_errors(p, c)
    fam = c["family"]
    results["random_same_family"] = random_peer_errors(p, lambda i: fam[i] > 0, k, draws, rng)
    results["random_all"] = random_peer_errors(p, lambda i: np.ones(len(fam), bool), k, draws, rng)
    persistence = np.abs(p["y_now"] - p["y_prev"])
    return results, persistence, c


def simplex(step=0.1):
    n = int(round(1 / step))
    return [(a * step, b * step, (n - a - b) * step) for a, b in product(range(n + 1), repeat=2) if a + b <= n]


def weight_grid(p, c, k, step=0.1):
    rows = []
    for w in simplex(step):
        sim = w[0] * c["norm_loc"] + w[1] * c["norm_drop"] + w[2] * c["norm_ret"]
        _, chg = peer_errors(p, top_k(sim, k))
        rows.append({"w_loc": round(w[0], 2), "w_dropout": round(w[1], 2), "w_retention": round(w[2], 2), "MAE_delta": float(np.nanmean(chg))})
    return rows


def main():
    parser = argparse.ArgumentParser(description="Peer-benchmark comparison of similarity measures")
    parser.add_argument("--origins", nargs="*", type=int, default=list(DEFAULT_ORIGINS))
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--n-boot", type=int, default=500)
    parser.add_argument("--draws", type=int, default=10)
    args = parser.parse_args()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    print("Loading:", INPUT_PATH)
    raw = pd.read_excel(INPUT_PATH, engine="openpyxl", usecols=lambda col: col in WANTED)
    for col in raw.columns:
        raw[col] = pd.to_numeric(raw[col], errors="coerce")
    raw = raw.dropna(subset=[COL_CAMPUS, COL_YEAR]).astype({COL_YEAR: int})
    df = raw.groupby([COL_CAMPUS, COL_YEAR], as_index=False).mean()
    outcomes = outcome_table(df)

    rows, ci_rows, grid_rows = [], [], []
    for outcome in ("ACT_mean", "SAT_mean"):
        for origin in args.origins:
            if outcome == "SAT_mean" and origin not in SAT_ORIGINS:
                continue
            p = prepare(df, outcomes, origin, outcome)
            if p is None:
                continue
            results, persistence, comps = evaluate_methods(p, args.k, args.draws)
            base = float(np.nanmean(persistence))
            for method, (lvl, chg) in results.items():
                rows.append({"outcome": outcome, "origin": origin, "method": method, "n": int(len(chg)),
                             "group": "trajectory_aware" if method in TRAJ_METHODS else "context_only",
                             "MAE_level": float(np.nanmean(lvl)), "MAE_delta": float(np.nanmean(chg)),
                             "MAE_persistence": base, "skill_delta_vs_persistence": 1 - float(np.nanmean(chg)) / base})
                ok = np.isfinite(chg)
                for ref, ref_err in (("eq3_original", results["eq3_original"][1]), ("persistence", persistence)):
                    if method == ref:
                        continue
                    both = ok & np.isfinite(ref_err)
                    mean, lo, hi = paired_bootstrap_diff(chg[both], ref_err[both], p["campus"][both], args.n_boot)
                    ci_rows.append({"outcome": outcome, "origin": origin, "method": method, "reference": ref,
                                    "mae_delta_diff": mean, "ci95_low": lo, "ci95_high": hi, "significant": bool(lo > 0 or hi < 0)})
            for g in weight_grid(p, comps, args.k):
                grid_rows.append({"outcome": outcome, "origin": origin, **g})
            print(f"  {outcome} origin {origin}: {len(p['campus'])} campuses")

    by_origin = pd.DataFrame(rows)
    summary = (by_origin.groupby(["outcome", "group", "method"])
               .agg(MAE_level=("MAE_level", "mean"), MAE_delta=("MAE_delta", "mean"), MAE_persistence=("MAE_persistence", "mean"),
                    mean_skill_vs_persistence=("skill_delta_vs_persistence", "mean")).reset_index()
               .sort_values(["outcome", "MAE_delta"]))
    grid = pd.DataFrame(grid_rows).groupby(["outcome", "w_loc", "w_dropout", "w_retention"], as_index=False)["MAE_delta"].mean()
    print(summary.round(3).to_string(index=False))

    with pd.ExcelWriter(OUTPUT_PATH, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="summary", index=False)
        by_origin.to_excel(writer, sheet_name="by_origin", index=False)
        pd.DataFrame(ci_rows).to_excel(writer, sheet_name="bootstrap_ci", index=False)
        grid.to_excel(writer, sheet_name="weight_grid_normalized", index=False)
        pd.DataFrame({"setting": ["k", "origins", "n_boot", "random_draws", "sat_origins", "trajectory_years"],
                      "value": [args.k, str(args.origins), args.n_boot, args.draws, str(SAT_ORIGINS), TRAJ_YEARS]}).to_excel(
            writer, sheet_name="config", index=False)
    print("Saved:", OUTPUT_PATH)


if __name__ == "__main__":
    main()
