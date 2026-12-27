import unittest

from paper_trade_bot.dream import counterfactual_data_quality, vol_band


class Gemini1056(unittest.TestCase):
    def test_vol_band_boundaries_gate_unchanged(self):
        self.assertEqual(vol_band(0.49), "lt_0.5")
        self.assertEqual(vol_band(1.646), "1.5_to_1.8")
        self.assertEqual(vol_band(2.0), "2plus")
        self.assertEqual(vol_band(None), "lt_0.5")

    def test_data_gap_rate_and_reasons(self):
        recs = [{"data_gap": "x", "data_gap_reason": "missing_bars"},
                {"data_gap": True},
                {"status": "resolved"}]
        q = counterfactual_data_quality(recs)
        self.assertEqual(q["records"], 3)
        self.assertEqual(q["data_gap"], 2)
        self.assertAlmostEqual(q["data_gap_rate"], 0.6667)
        self.assertEqual(q["data_gap_reasons"]["missing_bars"], 1)
        self.assertEqual(q["data_gap_reasons"]["unspecified_legacy"], 1)

    def test_empty_rate_none_not_zero(self):
        self.assertIsNone(counterfactual_data_quality([])["data_gap_rate"])


if __name__ == "__main__":
    unittest.main()
