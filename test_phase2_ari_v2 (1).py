import unittest

import numpy as np
import pandas as pd

import phase2_ari_v2 as ari


def frame():
    rng = np.random.default_rng(0)
    rows = []
    for campus in range(60):
        base_drop = rng.uniform(0, 10)
        for year in (2020, 2021, 2022, 2023):
            rows.append({
                "Campus": campus, "year": year,
                "ERW_SAT": rng.uniform(400, 700),
                "Campus_Dropout_2223": base_drop + rng.normal(0, 0.3),
                "Campus_Retention_2223": rng.uniform(0, 10),
            })
    return pd.DataFrame(rows)


class OrientationTests(unittest.TestCase):
    def test_bad_outcomes_rank_higher_value_as_higher_risk(self):
        df = frame()
        risk = ari.percentile_risk(df, "Campus_Dropout_2223", True)
        self.assertGreater(risk.corr(df["Campus_Dropout_2223"], method="spearman"), 0.99)

    def test_good_outcomes_rank_higher_value_as_lower_risk(self):
        df = frame()
        risk = ari.percentile_risk(df, "ERW_SAT", False)
        self.assertLess(risk.corr(df["ERW_SAT"], method="spearman"), -0.99)

    def test_percentile_is_within_year(self):
        df = pd.DataFrame({"year": [1, 1, 2, 2], "x": [1.0, 2.0, 100.0, 200.0]})
        self.assertEqual(ari.percentile_risk(df, "x", True).tolist(), [0.5, 1.0, 0.5, 1.0])

    def test_component_table_marks_dropout_and_retention_as_riskier_when_higher(self):
        self.assertTrue(ari.COMPONENT_SOURCES["dropout"][2])
        self.assertTrue(ari.COMPONENT_SOURCES["retention"][2])
        self.assertFalse(ari.COMPONENT_SOURCES["sat_erw"][2])


class TuningTests(unittest.TestCase):
    def setUp(self):
        ari.N_RANDOM, ari.N_REFINE = 60, 60
        self.df = frame()
        self.comps = ari.build_components(self.df)
        self.matrix = pd.DataFrame({k: self.comps[k].fillna(0.0) for k in ari.KEYS})
        self.targets = {"Dropout": ari.next_year_values(self.df, "Campus_Dropout_2223")}

    def test_next_year_values_pair_same_campus(self):
        t = self.targets["Dropout"]
        row = self.df[(self.df.Campus == 3) & (self.df.year == 2020)].index[0]
        expected = self.df[(self.df.Campus == 3) & (self.df.year == 2021)]["Campus_Dropout_2223"].iloc[0]
        self.assertAlmostEqual(t[row], expected)
        self.assertTrue(np.isnan(t[self.df[self.df.year == 2023].index[0]]))

    def test_outcomes_after_last_real_year_are_not_targets(self):
        df = pd.DataFrame({"Campus": [1, 1], "year": [2023, 2024], "Campus_Dropout_2223": [1.0, 1.0]})
        self.assertTrue(ari.next_year_values(df, "Campus_Dropout_2223").isna().all())

    def test_informative_component_gets_weight(self):
        train = self.df["year"] <= 2022
        weights, score, _ = ari.tune_weights(self.matrix, self.targets, train, ari.KEYS, ari.normalize_weights(ari.DEFAULT_WEIGHTS))
        self.assertGreater(weights["dropout"], 0.5)
        self.assertGreater(score, 0.8)

    def test_tuning_ignores_rows_outside_mask(self):
        train = self.df["year"] <= 2021
        defaults = ari.normalize_weights(ari.DEFAULT_WEIGHTS)
        first, _, _ = ari.tune_weights(self.matrix, self.targets, train, ari.KEYS, defaults)
        changed = {"Dropout": self.targets["Dropout"].where(train, 99.0)}
        second, _, _ = ari.tune_weights(self.matrix, changed, train, ari.KEYS, defaults)
        for k in ari.KEYS:
            self.assertAlmostEqual(first[k], second[k])

    def test_excluded_components_receive_zero_weight(self):
        train = self.df["year"] <= 2022
        active = [k for k in ari.KEYS if k not in ("dropout", "retention")]
        weights, _, _ = ari.tune_weights(self.matrix, self.targets, train, active, ari.normalize_weights(ari.DEFAULT_WEIGHTS))
        self.assertEqual(weights["dropout"], 0.0)
        self.assertEqual(weights["retention"], 0.0)
        self.assertAlmostEqual(sum(weights.values()), 1.0)


class HelperTests(unittest.TestCase):
    def test_drop_and_renormalize(self):
        w = ari.drop_and_renormalize({"a": 0.5, "b": 0.25, "c": 0.25}, ("a",))
        self.assertEqual(w, {"a": 0.0, "b": 0.5, "c": 0.5})

    def test_composite_scale(self):
        m = pd.DataFrame({"a": [1.0, 0.0], "b": [1.0, 0.0]})
        self.assertEqual(ari.composite(m, {"a": 0.5, "b": 0.5}).tolist(), [100.0, 0.0])


if __name__ == "__main__":
    unittest.main()
