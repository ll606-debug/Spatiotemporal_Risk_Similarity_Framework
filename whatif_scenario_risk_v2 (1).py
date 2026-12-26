"""
What-If scenario risk v2 (reviewer response: What-If inconsistency)
===================================================================
Recomputes the Academic Risk Index (ARI) for scenario inputs. The old What-If engine left the
stored baseline risk_score untouched, so its narrative reported "no change"; its own built-in
risk formula was a different index stored in another column. This script scores baseline and
scenario with the SAME ARI definition as phase2_ari_v2.py (within-year percentile ranks, corrected
dropout/retention orientation, decline component, one weight vector).

How a scenario is scored
------------------------
A scenario value is placed into the distribution of the same year as a hypothetical campus:
percentile = average rank among all campuses (the entity's own value removed first for a real
campus) divided by n + 1, which equals the pandas rank(pct=True, method="average") used by the
index. For a campus-type group the hypothetical entity is the group-average campus, so baseline
and scenario are both scored for that hypothetical campus. The stored mean campus risk_score is
reported only as a reference; it comes from a different aggregation and is not comparable.

Scenario metrics map to ARI inputs: ERW/Math SAT, English/Math ACT, dropout, retention, and
Part_Rate directly. Combined TSI (and Part_Rate when only SAT/ACT-specific targets are given)
moves by the mean change of the SAT/ACT-specific targets. Location is unchanged. The decline
component is recomputed from the 3-year campus means. Results are the index's mechanical
response to hypothetical values, not a forecast of real risk.

Input : phase3_predictions_ST_LLM.xlsx (the batch dataset)
Output: review_results_whatif_risk_v2/whatif_scenario_risk_v2.xlsx

Usage
-----
    python whatif_scenario_risk_v2.py
    python whatif_scenario_risk_v2.py --weights default
    python whatif_scenario_risk_v2.py --weights retuned_without_dropout_retention
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import batch_whatif_agent_allmax as allmax
import batch_whatif_agent_similarity_scores_v2 as v2
import phase2_ari_v2 as ari

ROOT = Path(__file__).resolve().parent
DEFAULT_DATA = ROOT / "phase3_predictions_ST_LLM.xlsx"
DEFAULT_WORKBOOK = ROOT / "review_results_ari_v2" / "phase2_analytics_ARI_v2.xlsx"
RESULTS_DIR = ROOT / "review_results_whatif_risk_v2"

COL_CAMPUS, COL_YEAR, COL_TYPE = ari.COL_CAMPUS, ari.COL_YEAR, ari.COL_LOCATION
MEASURE_COLS = [ari.COL_ERW, ari.COL_MATH, ari.COL_ACT_ENG, ari.COL_ACT_MATH, ari.COL_TSI]
INPUT_COLS = sorted({col for col, _, _ in ari.COMPONENT_SOURCES.values()})
EXTRA_COLS = ["Above_TSI_Both_Rate_SAT", "Above_TSI_Both_Rate_ACT", "Part_Rate_SAT", "Part_Rate_ACT"]
DIRECT_COLS = [ari.COL_ERW, ari.COL_MATH, ari.COL_ACT_ENG, ari.COL_ACT_MATH, ari.COL_DROPOUT, ari.COL_RETENTION,
               ari.COL_TSI, ari.COL_PART]
MODES = {"best_observed": v2.BEST_OBSERVED.target_fn, "theoretical_max": allmax.theoretical_max_targets}


def finite(value):
    return value is not None and np.isfinite(value)


def weights_for(variant, workbook=DEFAULT_WORKBOOK):
    if variant == "equal":
        return {k: 1.0 / len(ari.KEYS) for k in ari.KEYS}
    if variant == "default":
        return ari.normalize_weights(ari.DEFAULT_WEIGHTS)
    sheet = pd.read_excel(workbook, sheet_name="weights_used").set_index("component")
    if variant not in sheet.columns:
        raise SystemExit(f"Weight variant '{variant}' not in {workbook}; choices: equal, default, {', '.join(sheet.columns)}")
    return {k: float(sheet.loc[k, variant]) for k in ari.KEYS}


def apply_changes(inputs, extras, targets):
    """ARI inputs after applying scenario targets (see module docstring for the mapping)."""
    new = dict(inputs)
    for col in DIRECT_COLS:
        if col in targets and finite(targets[col]):
            new[col] = float(targets[col])
    for combined, parts in ((ari.COL_TSI, ("Above_TSI_Both_Rate_SAT", "Above_TSI_Both_Rate_ACT")),
                            (ari.COL_PART, ("Part_Rate_SAT", "Part_Rate_ACT"))):
        if combined in targets or not finite(inputs.get(combined)):
            continue
        deltas = [targets[c] - extras[c] for c in parts if c in targets and finite(targets[c]) and finite(extras.get(c))]
        if deltas:
            new[combined] = float(np.clip(inputs[combined] + np.mean(deltas), 0.0, 100.0))
    return new


class ScenarioRiskModel:
    def __init__(self, df, weights):
        self.weights = weights
        df = df.sort_values([COL_CAMPUS, COL_YEAR]).reset_index(drop=True).copy()
        for col in INPUT_COLS + EXTRA_COLS:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").replace([np.inf, -np.inf], np.nan)
        self.df = df
        self.dist = {}
        for col in INPUT_COLS:
            if col in df.columns:
                for year, group in df.groupby(COL_YEAR):
                    self.dist[(col, int(year))] = np.sort(group[col].dropna().to_numpy(float))
        self.mean3 = pd.DataFrame(index=df.index)
        drops = pd.DataFrame(index=df.index)
        for col in MEASURE_COLS:
            if col in df.columns:
                rolled = df.groupby(COL_CAMPUS)[col].rolling(window=3, min_periods=1).mean().reset_index(level=0, drop=True)
                self.mean3[col] = rolled
                drops[col] = (rolled - df[col]).clip(lower=0)
        raw = drops.max(axis=1).fillna(0.0) if not drops.empty else pd.Series(0.0, index=df.index)
        self.decline_min, self.decline_max = float(raw.min()), float(raw.max())

    def percentile(self, col, year, value, exclude=None):
        arr = self.dist.get((col, int(year)))
        if arr is None or not finite(value):
            return np.nan
        if finite(exclude):
            i = np.searchsorted(arr, exclude)
            if i < len(arr) and arr[i] == exclude:
                arr = np.delete(arr, i)
        less = np.searchsorted(arr, value, "left")
        ties = np.searchsorted(arr, value, "right") - less
        return (less + (ties + 2) / 2.0) / (len(arr) + 1)

    def decline_component(self, inputs, mean3):
        drops = [max(0.0, mean3[c] - inputs[c]) for c in MEASURE_COLS if finite(mean3.get(c)) and finite(inputs.get(c))]
        raw = max(drops) if drops else 0.0
        span = self.decline_max - self.decline_min
        return (raw - self.decline_min) / span if span > 0 else 0.0

    def score(self, inputs, mean3, year, exclude=None):
        exclude = exclude or {}
        comps = {}
        for key, (col, _, riskier) in ari.COMPONENT_SOURCES.items():
            pct = self.percentile(col, year, inputs.get(col, np.nan), exclude.get(col))
            comps[key] = 0.0 if not finite(pct) else (pct if riskier else 1.0 - pct)
        comps["decline"] = self.decline_component(inputs, mean3)
        total = sum(self.weights.get(k, 0.0) * comps[k] for k in comps)
        return float(np.clip(total, 0.0, 1.0) * 100.0), comps

    def _entity(self, rows):
        inputs = {c: float(rows[c].mean()) for c in INPUT_COLS if c in rows.columns and rows[c].notna().any()}
        extras = {c: float(rows[c].mean()) for c in EXTRA_COLS if c in rows.columns and rows[c].notna().any()}
        mean3 = {c: float(self.mean3.loc[rows.index, c].mean()) for c in self.mean3.columns if self.mean3.loc[rows.index, c].notna().any()}
        return inputs, extras, mean3

    def campus(self, campus, year):
        rows = self.df[(self.df[COL_CAMPUS] == campus) & (self.df[COL_YEAR] == year)]
        inputs, extras, mean3 = self._entity(rows)
        return inputs, extras, mean3, dict(inputs)

    def group(self, type_code, year):
        rows = self.df[(self.df[COL_TYPE] == type_code) & (self.df[COL_YEAR] == year)]
        if rows.empty:
            return None
        inputs, extras, mean3 = self._entity(rows)
        inputs[COL_TYPE] = float(type_code)
        return inputs, extras, mean3, rows

    def scenario(self, inputs, extras, mean3, year, targets, exclude=None):
        """Baseline and scenario ARI for one entity, with per-component weighted effects."""
        base_score, base_c = self.score(inputs, mean3, year, exclude)
        scn_inputs = apply_changes(inputs, extras, targets)
        scn_score, scn_c = self.score(scn_inputs, mean3, year, exclude)
        effects = {k: 100.0 * self.weights.get(k, 0.0) * (scn_c[k] - base_c[k]) for k in base_c}
        return {"baseline_ari": base_score, "scenario_ari": scn_score, "delta": scn_score - base_score,
                "effects": effects, "baseline_components": base_c, "scenario_components": scn_c}


def main():
    parser = argparse.ArgumentParser(description="Recompute the ARI for What-If scenarios")
    parser.add_argument("--data", default=str(DEFAULT_DATA))
    parser.add_argument("--weights", default="equal", help="equal, default, tuned, retuned_without_dropout_retention, ...")
    parser.add_argument("--ari-workbook", default=str(DEFAULT_WORKBOOK))
    parser.add_argument("--types", nargs="*", type=float, default=None)
    parser.add_argument("--years", nargs="*", type=int, default=None)
    args = parser.parse_args()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    weights = weights_for(args.weights, args.ari_workbook)
    print("Loading:", args.data, "| weights:", args.weights)
    df = pd.read_excel(args.data)
    model = ScenarioRiskModel(df, weights)

    rows, effect_rows = [], []
    pairs = sorted({(t, int(y)) for t, y in zip(model.df[COL_TYPE], model.df[COL_YEAR]) if pd.notna(t)})
    for type_code, year in pairs:
        if (args.types and type_code not in args.types) or (args.years and year not in args.years):
            continue
        entity = model.group(type_code, year)
        if entity is None:
            continue
        inputs, extras, mean3, group_rows = entity
        stored = pd.to_numeric(group_rows.get("risk_score"), errors="coerce").mean() if "risk_score" in group_rows else np.nan
        for mode, target_fn in MODES.items():
            targets = target_fn(group_rows)
            result = model.scenario(inputs, extras, mean3, year, targets)
            rows.append({"campus_type": type_code, "year": year, "mode": mode, "n_campuses": len(group_rows),
                         "baseline_ari_recomputed": result["baseline_ari"], "scenario_ari": result["scenario_ari"],
                         "delta_ari": result["delta"], "stored_mean_campus_risk_score": stored, "weights": args.weights})
            for comp, effect in result["effects"].items():
                effect_rows.append({"campus_type": type_code, "year": year, "mode": mode, "component": comp,
                                    "baseline_component": result["baseline_components"][comp],
                                    "scenario_component": result["scenario_components"][comp], "weighted_effect_on_ari": effect})
    scenario = pd.DataFrame(rows)
    effects = pd.DataFrame(effect_rows)
    summary = (scenario.groupby("mode").agg(groups=("delta_ari", "size"), mean_baseline=("baseline_ari_recomputed", "mean"),
                                            mean_scenario=("scenario_ari", "mean"), mean_delta=("delta_ari", "mean"),
                                            median_delta=("delta_ari", "median"),
                                            share_groups_lower_risk=("delta_ari", lambda s: float((s < 0).mean()))).reset_index())
    top = (effects.groupby(["mode", "component"])["weighted_effect_on_ari"].mean().reset_index()
           .sort_values(["mode", "weighted_effect_on_ari"]))
    print(summary.round(3).to_string(index=False))
    print(top.round(3).to_string(index=False))
    with pd.ExcelWriter(RESULTS_DIR / "whatif_scenario_risk_v2.xlsx", engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="summary", index=False)
        top.to_excel(writer, sheet_name="mean_component_effects", index=False)
        scenario.to_excel(writer, sheet_name="scenario_risk", index=False)
        effects.to_excel(writer, sheet_name="component_effects", index=False)
        pd.DataFrame({"setting": ["weights", "weight_values", "data", "method"],
                      "value": [args.weights, str({k: round(v, 4) for k, v in weights.items()}), args.data,
                                "ARI recomputed for hypothetical entity in the same-year distribution"]}).to_excel(
            writer, sheet_name="config", index=False)
    print("Saved:", RESULTS_DIR / "whatif_scenario_risk_v2.xlsx")


if __name__ == "__main__":
    main()
