import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

import batch_whatif_agent_peer_risk as pr


def sample():
    return pd.DataFrame({
        "Campus": [1, 2, 3, 4, 5, 6, 7, 8],
        "Campus_Type": [11, 11, 12, 12, 12, 13, 11, 21],
        "year": [2023, 2023, 2023, 2023, 2023, 2023, 2022, 2023],
        "risk_score": [40.00, 40.05, 40.10, 40.50, 39.95, 50.0, 40.02, 40.01],
        "Math_SAT": [500, 520, 560, 700, 540, 650, 800, 790],
        "Campus_Dropout_2223": [3.0, 2.0, 1.0, 0.0, 4.0, 0.5, 0.1, 0.0],
    })


class TypeFamilyTests(unittest.TestCase):
    def test_first_digit(self):
        self.assertEqual(pr.type_family(11.0), "1")
        self.assertEqual(pr.type_family(43), "4")
        self.assertEqual(pr.type_family(0.0), "0")
        self.assertIsNone(pr.type_family(np.nan))


class FindPeersTests(unittest.TestCase):
    def test_band_is_inclusive_same_year_and_family_only(self):
        peers, expanded = pr.find_peers(sample(), 2023, 40.0, band=0.10, family="1", min_peers=3)
        self.assertEqual(sorted(peers["Campus"]), [1, 2, 3, 5])  # not 8 (type 21), not 7 (other year)
        self.assertFalse(expanded)

    def test_no_family_includes_other_types(self):
        peers, _ = pr.find_peers(sample(), 2023, 40.0, band=0.10, family=None, min_peers=3)
        self.assertEqual(sorted(peers["Campus"]), [1, 2, 3, 5, 8])

    def test_widens_to_nearest_when_too_few(self):
        peers, expanded = pr.find_peers(sample(), 2023, 40.0, band=0.001, family="1", min_peers=3)
        self.assertTrue(expanded)
        self.assertEqual(sorted(peers["Campus"]), [1, 2, 5])

    def test_empty_pool(self):
        peers, _ = pr.find_peers(sample(), 1999, 40.0)
        self.assertTrue(peers.empty)


class PeerModeTests(unittest.TestCase):
    def group(self, df):
        return df[(df.Campus_Type == 11) & (df.year == 2023)]  # campuses 1 and 2, mean risk 40.025

    def test_targets_are_best_among_family_peers(self):
        df = sample()
        targets = pr.make_mode(df, band=0.10, same_family=True).target_fn(self.group(df))
        self.assertEqual(targets["Math_SAT"], 560)  # campus 4 (risk 40.5) and campus 8 (type 21) excluded
        self.assertEqual(targets["Campus_Dropout_2223"], 1.0)

    def test_any_type_mode_uses_other_families(self):
        df = sample()
        targets = pr.make_mode(df, band=0.10, same_family=False).target_fn(self.group(df))
        self.assertEqual(targets["Math_SAT"], 790)
        self.assertEqual(targets["Campus_Dropout_2223"], 0.0)

    def test_mode_name_encodes_settings(self):
        self.assertEqual(pr.make_mode(sample(), 0.1, True).name, "peer_risk_pm0.1_min5_type_digit")
        self.assertEqual(pr.make_mode(sample(), 0.25, False, 3).name, "peer_risk_pm0.25_min3_any_type")


class PeerLogTests(unittest.TestCase):
    def test_writes_peers_and_summary(self):
        df = sample()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "CampusType_11_Year_2023"
            folder.mkdir()
            (folder / "summary.json").write_text(
                json.dumps({"status": "ok", "campus_type_code": 11, "year": 2023}), encoding="utf-8")
            rows = pr.write_peer_logs(df, tmp, 0.10, True, 3)
            self.assertEqual(rows[0]["peer_count"], 4)
            self.assertAlmostEqual(rows[0]["band_used"], 0.075, places=3)
            self.assertFalse(rows[0]["expanded_to_nearest"])
            self.assertTrue((folder / "peers.csv").exists())
            self.assertTrue((Path(tmp) / "peer_summary.csv").exists())


if __name__ == "__main__":
    unittest.main()
