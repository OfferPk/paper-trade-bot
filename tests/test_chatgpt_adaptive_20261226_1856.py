"""ChatGPT 2026-12-26 18:56 diagnostic tests (qaida tabdeel nahi)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from paper_trade_bot.loss_attribution_audit import (
    counterfactual_record, loss_attribution, trade_cost_bridge,
    volume_cohort, volume_cohort_attribution)


class CostBridgeTest(unittest.TestCase):
    def test_bridge_reconciles_exact(self):
        row = trade_cost_bridge({
            "symbol": "BTCUSDT", "gross_pnl": 10.0, "fees": 1.0,
            "spread_cost": 0.5, "slippage_cost": 0.25, "net_pnl": 8.25})
        self.assertEqual(row["status"], "OK")
        self.assertEqual(row["total_costs"], 1.75)
        self.assertEqual(row["reconciliation_diff"], 0.0)

    def test_missing_cost_is_data_gap_not_zero(self):
        row = trade_cost_bridge({
            "symbol": "ETHUSDT", "gross_pnl": -2.0, "fees": 1.0,
            "net_pnl": -3.5})
        self.assertEqual(row["status"], "DATA_GAP")
        self.assertIsNone(row["total_costs"])
        self.assertIsNone(row["spread_cost"])
        self.assertIn("spread_cost", row["missing_fields"])


class AttributionTest(unittest.TestCase):
    TRADES = [
        {"symbol": "AAA", "direction": "long", "gross_pnl": 5.0,
         "net_pnl": 3.0, "volume_ratio": 3.5},
        {"symbol": "AAA", "direction": "short", "gross_pnl": -4.0,
         "net_pnl": -6.0, "volume_ratio": 1.5},
        {"symbol": "BBB", "direction": "long", "gross_pnl": -1.0,
         "net_pnl": -2.0, "volume_ratio": None},
    ]

    def test_group_by_symbol_exact(self):
        out = loss_attribution(self.TRADES, "symbol")
        self.assertEqual(out["AAA"]["trades"], 2)
        self.assertEqual(out["AAA"]["win"], 1)
        self.assertEqual(out["AAA"]["lose"], 1)
        self.assertEqual(out["AAA"]["gross_pnl"], 1.0)
        self.assertEqual(out["AAA"]["net_pnl"], -3.0)
        self.assertEqual(out["AAA"]["costs_implied"], 4.0)
        self.assertEqual(out["AAA"]["profit_factor"], 0.5)

    def test_volume_cohort_labels_diagnostic_only(self):
        self.assertEqual(volume_cohort(3.0), "3x_plus_diagnostic_only")
        self.assertEqual(volume_cohort(2.0), "2x_to_below_3x")
        self.assertIsNone(volume_cohort(None))
        out = volume_cohort_attribution(self.TRADES)
        self.assertEqual(out["3x_plus_diagnostic_only"]["trades"], 1)
        self.assertEqual(out["DATA_GAP"]["trades"], 1)


class CounterfactualTest(unittest.TestCase):
    def test_io_dry_run_record_not_executed_no_fill_no_pnl(self):
        rec = counterfactual_record({
            "symbol": "IOUSDT", "score": 96.25, "friction_r": 0.152,
            "volume_ratio": 3.312, "regime": "ranging",
            "hypothetical_fill_status": "NO_FILL",
            "net_pnl": 99.0, "mfe_r": 5.0})
        self.assertFalse(rec["executed"])
        self.assertIsNone(rec["net_pnl"])
        self.assertIsNone(rec["mfe_r"])
        self.assertIsNone(rec["net_r_1h"])

    def test_unknown_fill_status_becomes_pending(self):
        rec = counterfactual_record({"symbol": "X",
                                     "hypothetical_fill_status": "MAYBE"})
        self.assertEqual(rec["hypothetical_fill_status"], "PENDING")


if __name__ == "__main__":
    unittest.main()
