import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

import llm_compare_v2 as lc
import batch_whatif_agent_similarity_scores_v2 as v2

CHANGE_REF = {"Above_TSI_Both_Rate_SAT": 12.0, "Campus_Dropout_2223": 1.5, "Part_Rate_SAT": 20.0}


def baseline(**overrides):
    values = {"Above_TSI_Both_Rate_SAT": 30.0, "Part_Rate_SAT": 70.0, "Campus_Dropout_2223": 3.0}
    values.update(overrides)
    return pd.Series(values)


TARGETS = {"Above_TSI_Both_Rate_SAT": 60.0, "Campus_Dropout_2223": 0.5}


class TemplateAndCannedTests(unittest.TestCase):
    def test_template_is_valid_by_construction(self):
        raw = lc.template_recommendations(baseline(), TARGETS, CHANGE_REF)
        v = lc.score_response(raw, baseline(), CHANGE_REF)
        self.assertEqual(v["precision"], 1.0)
        self.assertEqual(v["recall"], 1.0)
        self.assertEqual(v["value_mismatches"], [])
        self.assertEqual(v["wrong_direction"], [])
        self.assertEqual(v["implausible_effects"], [])
        self.assertTrue(v["schema_ok"])

    def test_template_effect_is_half_the_smaller_size_and_signed(self):
        recs = json.loads(lc.template_recommendations(baseline(), TARGETS, CHANGE_REF))["recommendations"]
        by_code = {r["problem_code"]: r for r in recs}
        self.assertAlmostEqual(by_code["LOW_TSI_SAT"]["expected_change"], 6.0)    # half of p90 12 < gap 30
        self.assertAlmostEqual(by_code["HIGH_DROPOUT"]["expected_change"], -0.75)  # half of p90 1.5 < gap 2.5

    def test_canned_response_scores_poorly(self):
        v = lc.score_response(lc.CANNED_RESPONSE, baseline(), CHANGE_REF)
        self.assertGreater(len(v["value_mismatches"]), 0)

    def test_canned_response_flags_codes_without_data(self):
        v = lc.score_response(lc.CANNED_RESPONSE, pd.Series({"Part_Rate_SAT": 70.0}), CHANGE_REF)
        self.assertEqual(sorted(v["unknown_or_ungrounded_codes"]), ["HIGH_DROPOUT", "LOW_TSI_SAT"])


class StatisticsTests(unittest.TestCase):
    def test_metrics_from_sums(self):
        s = dict(zip(lc.COLS, [8, 1, 1, 2, 9, 1, 0, 0, 5, 5, 5]))
        m = lc.metrics_from_sums(s)
        self.assertAlmostEqual(m["precision"], 8 / 10)
        self.assertAlmostEqual(m["recall"], 8 / 10)
        self.assertAlmostEqual(m["hallucination_rate"], 1 / 10)
        self.assertAlmostEqual(m["value_mismatch_rate"], 1 / 9)
        self.assertEqual(m["schema_ok_rate"], 1.0)

    def test_bootstrap_interval_contains_point_and_is_ordered(self):
        rng = np.random.default_rng(0)
        mat = np.column_stack([rng.integers(0, 4, 40), rng.integers(0, 2, 40), np.zeros(40), rng.integers(0, 2, 40),
                               np.ones(40), np.zeros(40), np.zeros(40), np.zeros(40), np.ones(40), np.ones(40), np.ones(40)])
        out = lc.bootstrap_metrics(mat, n_boot=200)
        point, lo, hi = out["precision"]
        self.assertLessEqual(lo, point + 1e-9)
        self.assertGreaterEqual(hi, point - 1e-9)

    def test_group_f1_handles_empty_groups(self):
        mat = np.array([[0, 0, 0, 0], [2, 0, 0, 0], [0, 1, 0, 1]], float)
        np.testing.assert_allclose(lc.group_f1(mat), [1.0, 1.0, 0.0])

    def test_paired_difference_detects_clear_gap(self):
        mean, lo, hi = lc.paired_group_difference(np.full(30, 0.9), np.full(30, 0.5), n_boot=200)
        self.assertAlmostEqual(mean, 0.4)
        self.assertGreater(lo, 0)

    def test_consistency_measures_agreement(self):
        same = lc.consistency({"g1": [["A", "B"], ["A", "B"]], "g2": [["A"], ["A"]]})
        diff = lc.consistency({"g1": [["A"], ["B"]]})
        self.assertEqual(same[0], 1.0)
        self.assertEqual(same[1], 1.0)
        self.assertEqual(diff[0], 0.0)
        self.assertEqual(diff[1], 0.0)

    def test_jaccard_empty_sets(self):
        self.assertEqual(lc.jaccard([], []), 1.0)


class FakeClient:
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = 0

    def generate(self, prompt):
        self.calls += 1
        item = self.outputs.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class CallTests(unittest.TestCase):
    def test_success(self):
        self.assertEqual(lc.call_model(FakeClient(["{}"]), "p", retries=0), ("{}", None))

    def test_retries_then_succeeds(self):
        client = FakeClient([RuntimeError("busy"), "ok"])
        out, err = lc.call_model(client, "p", retries=1, backoff=(0,))
        self.assertEqual((out, err), ("ok", None))
        self.assertEqual(client.calls, 2)

    def test_sdk_error_strings_are_failures(self):
        out, err = lc.call_model(FakeClient(["[LLMClient] failed"]), "p", retries=0)
        self.assertIsNone(out)
        self.assertIn("[LLMClient]", err)

    def test_wrapped_provider_errors_are_failures(self):
        groq = "[GroqLLMClient] Error: Error code: 404 - {'error': {'code': 'model_not_found'}}"
        self.assertTrue(lc.is_error_response(groq))
        self.assertTrue(lc.is_error_response("[OllamaLLMClient] Connection error: refused"))
        self.assertTrue(lc.is_error_response(""))
        self.assertTrue(lc.is_error_response(None))
        out, err = lc.call_model(FakeClient([groq]), "p", retries=0)
        self.assertIsNone(out)
        self.assertIn("model_not_found", err)

    def test_real_answers_are_not_errors(self):
        self.assertFalse(lc.is_error_response('{"recommendations": []}'))
        self.assertFalse(lc.is_error_response("```json\n{}\n```"))
        self.assertFalse(lc.is_error_response("I cannot help with that."))

    def test_cache_ignores_failed_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "raw.jsonl"
            rows = [{"provider": "A", "group": "g", "rep": 0, "response": "x"},
                    {"provider": "A", "group": "g", "rep": 1, "response": None},
                    {"provider": "A", "group": "g", "rep": 2, "response": "[GroqLLMClient] Error: 404"}]
            path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
            cache = lc.load_cache(path)
        self.assertIn(("A", "g", 0), cache)
        self.assertNotIn(("A", "g", 1), cache)
        self.assertNotIn(("A", "g", 2), cache)


class SamplingTests(unittest.TestCase):
    def test_sampling_is_seeded_and_bounded(self):
        df = pd.DataFrame({"Campus_Type": [11, 11, 12, 12, 21, 21], "year": [2020, 2021, 2020, 2021, 2020, 2021]})
        a = lc.sample_groups(df, "Campus_Type", "year", 3)
        b = lc.sample_groups(df, "Campus_Type", "year", 3)
        self.assertEqual(a, b)
        self.assertEqual(len(a), 3)
        self.assertEqual(len(lc.sample_groups(df, "Campus_Type", "year", 50)), 6)

    def test_prompt_contains_rules_and_baseline(self):
        df = pd.DataFrame({"Campus": [1, 2], "Campus_Type": [11, 11], "year": [2022, 2022],
                           "Above_TSI_Both_Rate_SAT": [30.0, 40.0], "Campus_Dropout_2223": [3.0, 4.0]})
        g = lc.group_inputs(df, "Campus", "Campus_Type", None, "year", 11, 2022)
        self.assertIn("LOW_TSI_SAT", g["prompt"])
        self.assertIn("35.00", g["prompt"])
        self.assertIn("2 campuses", g["prompt"])


if __name__ == "__main__":
    unittest.main()
