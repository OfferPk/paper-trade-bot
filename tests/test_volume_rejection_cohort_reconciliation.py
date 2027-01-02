import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.diagnostics import (  # noqa: E402
    volume_rejection_cohort_reconciliation_v1 as audit)


def rec(i, ratio=1.2, status="RESOLVED", net_r=0.5, **kw):
    base = {"signal_id": f"s{i}", "event_id": f"e{i}",
            "volume_ratio": ratio, "status": status, "net_r": net_r,
            "other_failed_gates": []}
    base.update(kw)
    return base


class VolumeRejectionCohortTest(unittest.TestCase):
    def test_bands_and_no_fill_not_win_loss(self):
        out = audit([rec(1, 0.4), rec(2, 0.7), rec(3, 1.2),
                     rec(4, 1.7), rec(5, 2.5), rec(6, 3.5),
                     rec(7, 1.2, status="NO_FILL", net_r=None)])
        for band in ("<0.5", "0.5-0.99", "1.0-1.49", "1.5-<2.0",
                     "2.0-<3.0", "3.0+"):
            self.assertGreaterEqual(
                out["by_volume_band"][band]["candidates"], 1)
        self.assertEqual(out["by_volume_band"]["1.0-1.49"]["no_fill"], 1)
        self.assertEqual(
            out["by_volume_band"]["1.0-1.49"]["resolved_independent"], 1)

    def test_duplicate_signal_and_event_counted_once(self):
        out = audit([rec(1), rec(1), rec(2, event_id="e1")])
        self.assertEqual(out["duplicate_signals"], 1)
        self.assertEqual(out["counted"], 2)
        band = out["by_volume_band"]["1.0-1.49"]
        self.assertEqual(band["independent_events"], 1)
        self.assertEqual(band["resolved_independent"], 1)

    def test_insufficient_data_below_50(self):
        out = audit([rec(i) for i in range(10)])
        self.assertEqual(out["by_volume_band"]["1.0-1.49"]["verdict"],
                         "INSUFFICIENT_DATA")
        self.assertFalse(out["gate_relaxation_evidence"])
        self.assertEqual(out["rule_change"], "NONE")
        self.assertEqual(out["execution"], "NONE")

    def test_initial_and_stronger_thresholds(self):
        out = audit([rec(i) for i in range(50)])
        self.assertEqual(out["by_volume_band"]["1.0-1.49"]["verdict"],
                         "INITIAL_ASSESSMENT")
        out = audit([rec(i) for i in range(100)])
        self.assertEqual(out["by_volume_band"]["1.0-1.49"]["verdict"],
                         "STRONGER_SAMPLE")

    def test_overlap_and_expectancy(self):
        out = audit([rec(1, net_r=1.0),
                     rec(2, net_r=-0.5,
                         other_failed_gates=["friction"])])
        self.assertEqual(out["overlap"]["volume_only"]["candidates"], 1)
        self.assertEqual(out["overlap"]["multi_gate"]["candidates"], 1)
        self.assertEqual(
            out["overlap"]["multi_gate"]["net_expectancy_r"], -0.5)

    def test_missing_fields_completeness_and_immutable(self):
        rows = [rec(1), {"signal_id": "sx"}]
        snapshot = copy.deepcopy(rows)
        out = audit(rows)
        self.assertEqual(rows, snapshot)
        self.assertLess(out["completeness_pct"], 95)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")


if __name__ == "__main__":
    unittest.main()
