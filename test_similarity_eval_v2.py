import unittest

import numpy as np
import pandas as pd

import similarity_eval_v2 as se


def synthetic(n=60, seed=0):
    rng = np.random.default_rng(seed)
    types = rng.choice([11, 12, 21, 22, 31, 41], size=n)
    rows = []
    for i in range(n):
        base = 20 + 0.5 * (types[i] // 10) + rng.normal(0, 1)
        for year in range(2017, 2024):
            shift = 0.1 * (types[i] // 10) * (year - 2017)  # peers in a family drift together
            act = base + shift + rng.normal(0, 0.3)
            rows.append({"Campus": i, "year": year, "Campus_Type": float(types[i]), "NCES_Campus_Type": float(types[i]),
                         "Campus_Dropout_2122": rng.uniform(0, 5), "Campus_Dropout_2223": rng.uniform(0, 5),
                         "Campus_Retention_2223": rng.uniform(0, 10),
                         "English_ACT": act, "Math_ACT": act - 1, "ERW_SAT": 500.0, "Math_SAT": 500.0})
    return pd.DataFrame(rows)


class HelperTests(unittest.TestCase):
    def test_type_family(self):
        self.assertEqual(se.type_family(11.0), 1.0)
        self.assertEqual(se.type_family(43), 4.0)
        self.assertTrue(np.isnan(se.type_family(np.nan)))

    def test_simplex_covers_unit_sum(self):
        grid = se.simplex(0.1)
        self.assertEqual(len(grid), 66)
        self.assertTrue(all(abs(sum(w) - 1.0) < 1e-9 for w in grid))

    def test_top_k_excludes_self(self):
        sim = np.eye(5) * 10 + np.random.default_rng(0).random((5, 5))
        idx = se.top_k(sim, 2)
        self.assertEqual(idx.shape, (5, 2))
        self.assertTrue(all(i not in idx[i] for i in range(5)))

    def test_euclid_similarity_is_largest_on_diagonal(self):
        vec = np.random.default_rng(1).normal(size=(6, 3))
        sim = se.euclid_similarity(vec)
        self.assertTrue(np.allclose(np.diag(sim), 0.0))
        self.assertTrue((sim <= 1e-9).all())

    def test_positive_or_one(self):
        self.assertEqual(se.positive_or_one(np.nan), 1.0)
        self.assertEqual(se.positive_or_one(0.0), 1.0)
        self.assertEqual(se.positive_or_one(2.5), 2.5)


class NormalizationTests(unittest.TestCase):
    def setUp(self):
        df = synthetic()
        outcomes = se.outcome_table(df)
        self.p = se.prepare(df, outcomes, 2023, "ACT_mean")
        self.c = se.components(self.p)

    def test_normalized_terms_are_bounded(self):
        for key in ("norm_drop", "norm_ret", "norm_loc", "traj"):
            self.assertGreaterEqual(self.c[key].min(), 0.0)
            self.assertLessEqual(self.c[key].max(), 1.0 + 1e-9)

    def test_original_terms_are_unbounded_below(self):
        p = dict(self.p)
        p["dropout"] = np.linspace(0, 10, len(p["dropout"]))
        self.assertLess(se.components(p)["orig_drop"].min(), -1.0)

    def test_normalized_location_is_ordinal(self):
        same_code = np.flatnonzero(self.p["type_code"] == self.p["type_code"][0])
        other_family = np.flatnonzero(np.array([se.type_family(c) for c in self.p["type_code"]]) != se.type_family(self.p["type_code"][0]))
        self.assertEqual(self.c["norm_loc"][0, same_code[1]], 1.0)
        self.assertEqual(self.c["norm_loc"][0, other_family[0]], 0.0)

    def test_gower_similarity_in_unit_interval(self):
        self.assertGreaterEqual(self.c["gower_sim"].min(), 0.0)
        self.assertLessEqual(self.c["gower_sim"].max(), 1.0 + 1e-9)


class EvaluationTests(unittest.TestCase):
    def test_prepare_requires_both_years(self):
        df = synthetic()
        outcomes = se.outcome_table(df)
        self.assertIsNone(se.prepare(df, outcomes, 2030, "ACT_mean"))

    def test_all_methods_return_finite_errors(self):
        df = synthetic()
        p = se.prepare(df, se.outcome_table(df), 2023, "ACT_mean")
        results, persistence, _ = se.evaluate_methods(p, k=5, draws=3)
        self.assertEqual(set(results), set(se.CONTEXT_METHODS + se.TRAJ_METHODS))
        for level, change in results.values():
            self.assertEqual(len(level), len(p["campus"]))
            self.assertTrue(np.isfinite(change).mean() > 0.9)
        self.assertEqual(len(persistence), len(p["campus"]))

    def test_family_mean_uses_only_same_family(self):
        p = {"y_now": np.array([10.0, 12.0, 30.0, 32.0]), "y_prev": np.array([9.0, 10.0, 29.0, 30.0]),
             "type_code": np.array([11.0, 12.0, 21.0, 22.0])}
        c = {"family": (np.array([[1, 1, 0, 0], [1, 1, 0, 0], [0, 0, 1, 1], [0, 0, 1, 1]], float))}
        level, change = se.family_errors(p, c)
        self.assertTrue(np.allclose(level, [2.0, 2.0, 2.0, 2.0]))
        self.assertTrue(np.allclose(change, [abs(9 + 2 - 10), abs(10 + 1 - 12), abs(29 + 2 - 30), abs(30 + 1 - 32)]))

    def test_same_family_drift_is_learnt_by_context_peers(self):
        df = synthetic(n=120, seed=3)
        p = se.prepare(df, se.outcome_table(df), 2023, "ACT_mean")
        results, persistence, _ = se.evaluate_methods(p, k=8, draws=5)
        self.assertLess(np.nanmean(results["family_mean"][0]), np.nanmean(results["random_all"][0]))


if __name__ == "__main__":
    unittest.main()
