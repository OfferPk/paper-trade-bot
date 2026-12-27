import json
import unittest
from pathlib import Path

from paper_trade_bot.wallet_loss_audit import (
    benchmark_label, friction_bridge, scanner_rejection_attribution, sleeve_stats)


class ChatGPT0656Test(unittest.TestCase):
    def test_real_wallet_bridge_both_drivers(self):
        w = json.loads(Path("data/wallet_20.json").read_text())
        b = friction_bridge(w["initial_capital"], w["balance"], w["closed_trades"])
        self.assertTrue(b["bridge_reconciles"])
        self.assertTrue(b["balance_reconciled"])
        self.assertEqual(b["reconciliation_difference"], 0.0)
        self.assertFalse(b["spread_recorded"])  # None, double-count nahi
        self.assertEqual(b["loss_driver"],
                         "dono_signal_gross_negative_aur_costs_ne_nuqsan_barhaya")
        self.assertFalse(b["qaida_tabdeeli"])

    def test_scanner_overlap_not_summed(self):
        s = scanner_rejection_attribution([
            {"symbol": "TIAUSDT", "score": 89.95, "regime": "ranging",
             "rejection_reasons": ["scout_volume"]},
            {"symbol": "TAOUSDT", "score": 85.83, "regime": "choppy",
             "rejection_reasons": ["choppy", "friction", "scout_volume"]}])
        self.assertEqual(s["candidate_count"], 2)
        self.assertEqual(s["gate_pass_count"], 0)
        self.assertEqual(sum(s["primary_rejection_counts"].values()), 2)
        self.assertTrue(s["overlap_counts_must_not_be_summed"])

    def test_sleeve_and_benchmark(self):
        st = sleeve_stats("wallet", [3.0, -1.0, -2.0])
        self.assertEqual(st["expectancy"], 0.0)
        self.assertEqual(st["profit_factor"], 1.0)
        self.assertEqual(benchmark_label(10), "INSUFFICIENT_DATA")
        self.assertEqual(benchmark_label(60, 90), "INSUFFICIENT_DATA_COMPLETENESS")
        self.assertEqual(benchmark_label(60, 96), "INITIAL_COMPARISON_50")


if __name__ == "__main__":
    unittest.main()
