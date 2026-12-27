import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.audit_validation import (
    forensic_signal_record, reconcile_trades, rejection_matrix)


def trade(**kw):
    base = {"account": "50x", "symbol": "AAAUSDT", "opened_at": "t1",
            "exit": 1.0, "exit_at": "t2", "gross_pnl_before_costs": 1.0,
            "costs": {"fees": 0.3, "slippage": 0.1}, "pnl": 0.6}
    base.update(kw)
    return base


class AuditValidationTest(unittest.TestCase):
    def test_reconciles_exact(self):
        r = reconcile_trades([trade()])
        self.assertEqual(r["verdict"], "RECONCILED")
        self.assertEqual(r["rows"][0]["reconciliation_diff"], 0.0)
        self.assertTrue(r["dataset_hash"])

    def test_missing_costs_data_gap_not_zero(self):
        r = reconcile_trades([trade(costs=None, gross_pnl_before_costs=None)])
        self.assertEqual(r["rows"][0]["status"], "DATA_GAP")
        self.assertIsNone(r["rows"][0]["total_costs"])
        self.assertEqual(r["verdict"], "INSUFFICIENT_DATA")

    def test_duplicate_and_missing_exit(self):
        r = reconcile_trades([trade(), trade(exit=None, exit_at=None)])
        self.assertEqual(len(r["duplicate_ids"]), 1)
        self.assertEqual(r["missing_exit"], 1)

    def test_unexplained_diff(self):
        r = reconcile_trades([trade(pnl=0.5)])
        self.assertEqual(r["unexplained_diff_count"], 1)
        self.assertEqual(r["verdict"], "INSUFFICIENT_DATA")

    def test_forensic_record_no_execute(self):
        rec = forensic_signal_record(
            {"symbol": "KASUSDT", "score": 91.45, "friction_r": 0.232,
             "gate_outcome": "friction_reject",
             "rejection_reasons": ["FRICTION"]})
        self.assertEqual(rec["execution"], "none")
        self.assertEqual(rec["counterfactual"]["status"], "PENDING")
        self.assertIsNone(rec["counterfactual"]["net_r"])

    def test_rejection_matrix_overlap_not_summed(self):
        m = rejection_matrix([
            {"rejection_reasons": ["FRICTION", "SCOUT_VOLUME"]},
            {"rejection_reasons": ["CHOPPY"]}])
        self.assertEqual(m["events"], 2)
        self.assertEqual(m["all_reason_counts"]["SCOUT_VOLUME"], 1)
        self.assertEqual(m["verdict"], "INSUFFICIENT_DATA")


if __name__ == "__main__":
    unittest.main()
