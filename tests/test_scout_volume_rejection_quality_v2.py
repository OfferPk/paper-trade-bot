import sys, unittest
sys.path.insert(0, "src")
from paper_trade_bot.diagnostics import (
    scout_volume_rejection_quality_reconciliation_v2 as audit)

def rec(i, ratio=1.2, status="RESOLVED", net=0.1, **kw):
    r = {"signal_id": f"s{i}", "event_id": f"e{i}", "config_version": "v1",
         "volume_ratio": ratio, "status": status, "net_r": net}
    r.update(kw); return r

class TestV2(unittest.TestCase):
    def test_empty_data_insufficient(self):
        out = audit([])
        self.assertEqual(out["verdict"], "DATA_INSUFFICIENT")
        self.assertEqual(out["execution"], "NONE")
        self.assertFalse(out["gate_relaxation_evidence"])

    def test_duplicate_signal_and_event_counted_once(self):
        rows = [rec(1), rec(1), rec(2, event_id="e1")]
        out = audit(rows)
        self.assertEqual(out["duplicate_signals"], 1)
        band = out["by_volume_band"]["1.0-1.49"]
        self.assertEqual(band["independent_events"], 1)
        self.assertEqual(band["resolved_independent"], 1)

    def test_no_fill_and_pending_not_in_pnl(self):
        rows = [rec(i, status="NO_FILL", net=None) for i in range(25)]
        rows += [rec(100 + i, status="PENDING", net=None) for i in range(5)]
        band = audit(rows)["by_volume_band"]["1.0-1.49"]
        self.assertEqual(band["no_fill"], 25)
        self.assertEqual(band["pending"], 5)
        self.assertIsNone(band["net_expectancy_r"])
        self.assertEqual(band["verdict"], "INSUFFICIENT_DATA")

    def test_exploratory_tier_20_to_49(self):
        rows = [rec(i) for i in range(30)]
        band = audit(rows)["by_volume_band"]["1.0-1.49"]
        self.assertEqual(band["sample_tier"], "preliminary_30_49")
        self.assertEqual(band["verdict"], "EXPLORATORY_ONLY")

    def test_bands_not_combined_for_target(self):
        rows = [rec(i, ratio=0.7) for i in range(30)]
        rows += [rec(100 + i, ratio=1.7) for i in range(30)]
        out = audit(rows)
        self.assertEqual(out["by_volume_band"]["0.5-0.99"]["verdict"],
                         "EXPLORATORY_ONLY")
        self.assertEqual(out["by_volume_band"]["1.5-<2.0"]["verdict"],
                         "EXPLORATORY_ONLY")

    def test_positive_candidate_still_no_rule_change(self):
        rows = [rec(i, net=0.2) for i in range(60)]
        out = audit(rows)
        band = out["by_volume_band"]["1.0-1.49"]
        self.assertEqual(band["verdict"], "POSITIVE_EVIDENCE_CANDIDATE")
        self.assertEqual(out["rule_change"], "NONE")
        self.assertTrue(out["chief_approval_required_for_rule_change"])

    def test_negative_expectancy_no_edge(self):
        rows = [rec(i, net=-0.2) for i in range(60)]
        band = audit(rows)["by_volume_band"]["1.0-1.49"]
        self.assertEqual(band["verdict"], "NO_EDGE_EVIDENCE")

    def test_incomplete_records_data_insufficient(self):
        rows = [rec(i) for i in range(60)]
        for r in rows[:10]:
            r.pop("config_version")
        out = audit(rows)
        self.assertLess(out["completeness_pct"], 95)
        self.assertEqual(out["verdict"], "DATA_INSUFFICIENT")

if __name__ == "__main__":
    unittest.main()
