import unittest

import numpy as np
import pandas as pd

import phase3_eval_v2 as ev


def frame():
    rows = []
    for campus in (1, 2, 3):
        for year, value in ((2020, 100.0), (2021, 100.0), (2022, 130.0)):
            rows.append({"Campus": campus, "year": year, "ERW_SAT": value + campus})
    rows.append({"Campus": 4, "year": 2022, "ERW_SAT": 90.0})  # no earlier years
    return pd.DataFrame(rows)


class LagTests(unittest.TestCase):
    def test_lag_uses_calendar_year_not_row_position(self):
        df = pd.DataFrame({"Campus": [1, 1], "year": [2018, 2020], "ERW_SAT": [10.0, 20.0]})
        lag1 = ev.lag_values(df, "ERW_SAT", 1)
        lag2 = ev.lag_values(df, "ERW_SAT", 2)
        self.assertTrue(np.isnan(lag1.iloc[1]))
        self.assertEqual(lag2.iloc[1], 10.0)

    def test_missing_lag_stays_missing(self):
        df = frame()
        lag1 = ev.lag_values(df, "ERW_SAT", 1)
        self.assertTrue(np.isnan(lag1[df.Campus == 4].iloc[0]))


class RepeatCheckTests(unittest.TestCase):
    def test_detects_carried_forward_years(self):
        out = ev.repeat_check(frame(), ["ERW_SAT"]).set_index("year")["share_identical_to_prior_year"]
        self.assertEqual(out[2021], 1.0)
        self.assertEqual(out[2022], 0.0)


class MetricTests(unittest.TestCase):
    def test_scale_metrics(self):
        m = ev.scale_metrics([10.0, 20.0], [11.0, 18.0], 35.0)
        self.assertAlmostEqual(m["MAE"], 1.5)
        self.assertAlmostEqual(m["MAE_pct_of_range"], 100 * 1.5 / 35)
        self.assertEqual(m["acc_within_5pct_of_range"], 50.0)  # tolerance 1.75: |1| ok, |2| not

    def test_same_error_is_judged_by_scale(self):
        err = np.array([20.0, 20.0])
        sat = ev.scale_metrics([500.0, 500.0], 500 + err, 600.0)
        act = ev.scale_metrics([20.0, 20.0], 20 + err, 35.0)
        self.assertEqual(sat["acc_within_5pct_of_range"], 100.0)
        self.assertEqual(act["acc_within_5pct_of_range"], 0.0)


class BootstrapTests(unittest.TestCase):
    def test_identical_errors_give_zero_difference(self):
        e = np.abs(np.random.default_rng(0).normal(size=50))
        mean, lo, hi = ev.paired_bootstrap_diff(e, e, np.arange(50), n_boot=200)
        self.assertEqual((mean, lo, hi), (0.0, 0.0, 0.0))

    def test_clear_difference_is_significant(self):
        rng = np.random.default_rng(1)
        a = np.abs(rng.normal(5, 1, 200))
        b = np.abs(rng.normal(1, 1, 200))
        mean, lo, hi = ev.paired_bootstrap_diff(a, b, np.arange(200), n_boot=300)
        self.assertGreater(lo, 0)
        self.assertGreater(mean, 3)

    def test_clusters_are_resampled_together(self):
        a = np.array([1.0, 1.0, 5.0, 5.0])
        b = np.zeros(4)
        mean, lo, hi = ev.paired_bootstrap_diff(a, b, np.array([1, 1, 2, 2]), n_boot=200)
        self.assertEqual(mean, 3.0)
        self.assertLessEqual(lo, 3.0)
        self.assertGreaterEqual(hi, 3.0)


class EvaluationTests(unittest.TestCase):
    def test_persistence_row_has_zero_skill_and_no_leakage(self):
        rng = np.random.default_rng(0)
        rows = []
        for campus in range(80):
            base = rng.uniform(400, 600)
            for year in range(2016, 2024):
                rows.append({"Campus": campus, "year": year, "ERW_SAT": base + rng.normal(0, 10)})
        df = pd.DataFrame(rows)
        df["year_norm"] = df["year"]
        df, features = ev.build_features(df)
        metrics, cis = ev.evaluate_origin(df, features, "ERW_SAT", 2023, n_boot=50, tune_enabled=False)
        by_model = {r["model"]: r for r in metrics}
        self.assertAlmostEqual(by_model["persistence"]["skill_vs_persistence"], 0.0)
        test_rows = df[(df.year == 2023) & df["ERW_SAT_lag1"].notna()]
        self.assertEqual(by_model["persistence"]["n"], len(test_rows))
        self.assertEqual({r["n"] for r in metrics}, {len(test_rows)})
        self.assertTrue(any(c["model_b"] == "persistence" for c in cis))

    def test_years_after_last_valid_year_are_not_used(self):
        df = pd.DataFrame([{"Campus": c, "year": y, "ERW_SAT": 500.0 + c} for c in range(60) for y in range(2016, 2025)])
        df["year_norm"] = df["year"]
        df, features = ev.build_features(df)
        metrics, _ = ev.evaluate_origin(df, features, "ERW_SAT", 2024, n_boot=20, tune_enabled=False)
        self.assertEqual(metrics, [])


if __name__ == "__main__":
    unittest.main()
