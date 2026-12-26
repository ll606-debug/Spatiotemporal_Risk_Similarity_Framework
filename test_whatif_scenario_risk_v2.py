import unittest

import numpy as np
import pandas as pd

import phase2_ari_v2 as ari
import whatif_scenario_risk_v2 as wr


def synthetic(n=80, years=(2019, 2020, 2021, 2022), seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for campus in range(n):
        ctype = float(rng.choice([11, 12, 21, 31, 41]))
        base = rng.uniform(400, 650)
        for year in years:
            rows.append({
                "Campus": campus, "year": year, "Campus_Type": ctype,
                "ERW_SAT": round(base + rng.normal(0, 25)), "Math_SAT": round(base - 20 + rng.normal(0, 25)),
                "English_ACT": round(20 + (base - 500) / 40 + rng.normal(0, 1.5), 1),
                "Math_ACT": round(19 + (base - 500) / 40 + rng.normal(0, 1.5), 1),
                "Above_TSI_Both_Rate": round(rng.uniform(10, 80), 1), "Part_Rate": round(rng.uniform(20, 95), 1),
                "Above_TSI_Both_Rate_SAT": round(rng.uniform(10, 80), 1), "Above_TSI_Both_Rate_ACT": round(rng.uniform(10, 80), 1),
                "Part_Rate_SAT": round(rng.uniform(20, 95), 1), "Part_Rate_ACT": round(rng.uniform(20, 95), 1),
                "Campus_Dropout_2223": round(rng.uniform(0, 8), 1), "Campus_Retention_2223": round(rng.uniform(0, 12), 1),
            })
    return pd.DataFrame(rows)


def reference_scores(df, weights):
    """The ARI exactly as phase2_ari_v2 computes it for every row."""
    d = df.sort_values(["Campus", "year"]).reset_index(drop=True)
    comps = ari.build_components(d)
    matrix = pd.DataFrame({k: comps[k].fillna(0.0) for k in ari.KEYS})
    return d, ari.composite(matrix, weights)


class ReproductionTests(unittest.TestCase):
    def test_unchanged_campus_reproduces_the_stored_index_exactly(self):
        df = synthetic()
        for variant in ("equal", "default"):
            weights = wr.weights_for(variant)
            d, ref = reference_scores(df, weights)
            model = wr.ScenarioRiskModel(df, weights)
            for campus, year in ((3, 2021), (17, 2022), (40, 2019), (79, 2020)):
                inputs, extras, mean3, exclude = model.campus(campus, year)
                score, _ = model.score(inputs, mean3, year, exclude)
                expected = ref[(d.Campus == campus) & (d.year == year)].iloc[0]
                self.assertAlmostEqual(score, expected, places=8, msg=f"{variant} {campus} {year}")

    def test_inserted_percentile_matches_pandas_rank_with_ties(self):
        values = pd.Series([1.0, 2.0, 2.0, 2.0, 5.0, 9.0])
        pandas_pct = values.rank(pct=True, method="average")
        arr = np.sort(values.to_numpy())
        model = wr.ScenarioRiskModel.__new__(wr.ScenarioRiskModel)
        model.dist = {("x", 2020): arr}
        for i, v in enumerate(values):
            self.assertAlmostEqual(model.percentile("x", 2020, v, exclude=v), pandas_pct.iloc[i])


class ScenarioTests(unittest.TestCase):
    def setUp(self):
        self.df = synthetic()
        self.model = wr.ScenarioRiskModel(self.df, wr.weights_for("equal"))
        self.inputs, self.extras, self.mean3, self.exclude = self.model.campus(5, 2022)

    def run_scenario(self, targets):
        return self.model.scenario(self.inputs, self.extras, self.mean3, 2022, targets, self.exclude)

    def test_no_change_gives_zero_delta(self):
        self.assertAlmostEqual(self.run_scenario({})["delta"], 0.0)

    def test_better_scores_lower_risk(self):
        out = self.run_scenario({"Math_SAT": 800.0, "ERW_SAT": 800.0})
        self.assertLess(out["delta"], 0)

    def test_worse_scores_raise_risk(self):
        self.assertGreater(self.run_scenario({"Math_ACT": 5.0})["delta"], 0)

    def test_lower_dropout_lowers_risk_and_higher_dropout_raises_it(self):
        self.assertLess(self.run_scenario({"Campus_Dropout_2223": 0.0})["delta"], 0)
        self.assertGreater(self.run_scenario({"Campus_Dropout_2223": 99.0})["delta"], 0)

    def test_unrelated_metric_does_not_change_risk(self):
        self.assertAlmostEqual(self.run_scenario({"Max_Equity_Gap": 0.0, "Total_SAT": 1600.0})["delta"], 0.0)

    def test_participation_improvement_lowers_risk(self):
        self.assertLess(self.run_scenario({"Part_Rate": 100.0})["delta"], 0)

    def test_specific_tsi_targets_move_combined_tsi(self):
        extras = {"Above_TSI_Both_Rate_SAT": 40.0, "Above_TSI_Both_Rate_ACT": 20.0}
        new = wr.apply_changes({"Above_TSI_Both_Rate": 30.0}, extras,
                               {"Above_TSI_Both_Rate_SAT": 60.0, "Above_TSI_Both_Rate_ACT": 30.0})
        self.assertAlmostEqual(new["Above_TSI_Both_Rate"], 30.0 + (20 + 10) / 2)

    def test_combined_tsi_is_capped(self):
        extras = {"Above_TSI_Both_Rate_SAT": 10.0}
        new = wr.apply_changes({"Above_TSI_Both_Rate": 95.0}, extras, {"Above_TSI_Both_Rate_SAT": 100.0})
        self.assertEqual(new["Above_TSI_Both_Rate"], 100.0)

    def test_effects_add_up_to_the_delta_unless_clipped(self):
        out = self.run_scenario({"Math_SAT": 700.0, "Campus_Dropout_2223": 1.0})
        self.assertAlmostEqual(sum(out["effects"].values()), out["delta"], places=8)

    def test_decline_component_responds_to_improvement(self):
        base = self.model.decline_component(self.inputs, self.mean3)
        better = dict(self.inputs, ERW_SAT=self.inputs["ERW_SAT"] + 200, Math_SAT=self.inputs["Math_SAT"] + 200)
        self.assertLessEqual(self.model.decline_component(better, self.mean3), base)


class GroupTests(unittest.TestCase):
    def test_group_unchanged_and_all_max(self):
        df = synthetic(n=120)
        model = wr.ScenarioRiskModel(df, wr.weights_for("equal"))
        inputs, extras, mean3, rows = model.group(11.0, 2022)
        none = model.scenario(inputs, extras, mean3, 2022, {})
        self.assertAlmostEqual(none["delta"], 0.0)
        best = model.scenario(inputs, extras, mean3, 2022, {"ERW_SAT": 800.0, "Math_SAT": 800.0, "English_ACT": 36.0,
                                                           "Math_ACT": 36.0, "Part_Rate": 100.0, "Campus_Dropout_2223": 0.0,
                                                           "Campus_Retention_2223": 0.0})
        self.assertLess(best["delta"], -5)

    def test_missing_group_returns_none(self):
        model = wr.ScenarioRiskModel(synthetic(), wr.weights_for("equal"))
        self.assertIsNone(model.group(99.0, 2022))

    def test_weight_variants_are_normalised(self):
        for variant in ("equal", "default"):
            self.assertAlmostEqual(sum(wr.weights_for(variant).values()), 1.0)


if __name__ == "__main__":
    unittest.main()
