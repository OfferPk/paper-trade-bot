"""Claude report #26 diagnostic tests: per-gate counts + rotation confound."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from paper_trade_bot.diagnostics import (  # noqa: E402
    cohort_rotation_confound,
    per_gate_blocking_counts,
)


class PerGateBlockingCountsTest(unittest.TestCase):
    def test_evaluated_equals_passed_plus_rejected(self):
        cands = [
            {"symbol": "A", "gates": {"trend": True, "volume": True}},
            {"symbol": "B", "gates": {"trend": False, "volume": True}},
            {"symbol": "C", "gates": {"trend": False, "volume": False}},
        ]
        out = per_gate_blocking_counts(cands)
        self.assertEqual(out["evaluated"], 3)
        self.assertEqual(out["passed"], 1)
        self.assertEqual(out["rejected"], 2)
        self.assertTrue(out["invariant_ok"])
        self.assertEqual(out["blocked_by"], {"trend": 2, "volume": 1})
        self.assertEqual(out["solely_blocked_by"], {"trend": 1})
        self.assertFalse(out["blocks_entry"])

    def test_missing_gate_record_is_incomplete_not_passed(self):
        out = per_gate_blocking_counts([{"symbol": "X", "gates": {}}])
        self.assertEqual(out["passed"], 0)
        self.assertEqual(out["incomplete_gate_records"], ["X"])
        self.assertTrue(out["invariant_ok"])

    def test_zero_signal_hour_counts_every_gate(self):
        cands = [{"symbol": s,
                  "gates": {"trend": False, "volume": False,
                            "cost": True}}
                 for s in ("A", "B")]
        out = per_gate_blocking_counts(cands)
        self.assertEqual(out["passed"], 0)
        self.assertEqual(out["blocked_by"]["trend"], 2)
        self.assertEqual(out["solely_blocked_by"], {})


class CohortRotationConfoundTest(unittest.TestCase):
    def test_each_timeframe_fixed_hours_every_day(self):
        out = cohort_rotation_confound(anchor_hour=13)
        self.assertEqual(out["hours_by_timeframe"][15],
                         [1, 4, 7, 10, 13, 16, 19, 22])
        self.assertEqual(out["hours_by_timeframe"][30],
                         [2, 5, 8, 11, 14, 17, 20, 23])
        self.assertEqual(out["hours_by_timeframe"][60],
                         [0, 3, 6, 9, 12, 15, 18, 21])
        self.assertTrue(out["confounded_with_time_of_day"])
        self.assertFalse(out["blocks_entry"])


if __name__ == "__main__":
    unittest.main()
