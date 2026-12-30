import unittest
from paper_trade_bot.diagnostics import (
    dry_run_pass_integrity_and_cost_audit_v1 as audit)

NOW = "2026-12-30T13:05:00+05:00"
def rec(**kw):
    base = {"event_id": "e1", "symbol": "ARTXUSDT",
            "signal_time": "2026-12-30T13:00:00+05:00",
            "candle_complete": True, "score": 93.0, "rsi": 74.34,
            "volume_ratio": 2.735, "gate_config_version": "v1",
            "gates": {"macro": "PASS", "scout_volume": "PASS",
                      "friction": "PASS"},
            "entry_fee_r": 0.04, "exit_fee_r": 0.04,
            "slippage_r": 0.021, "spread_r": 0.0,
            "counterfactual_gross_r": 1.0}
    base.update(kw); return base

class TestDryRunPassAudit(unittest.TestCase):
    def test_dry_run_pass_no_execution_no_ledger(self):
        row = audit([rec()], now=NOW)["records"][0]
        self.assertTrue(row["dry_run_pass"])
        self.assertEqual(row["execution"], "NONE")
        self.assertIsNone(row["ledger_pnl"])
    def test_failed_gate_score_no_bypass(self):
        row = audit([rec(gates={"macro": "FAIL"})], now=NOW)["records"][0]
        self.assertFalse(row["dry_run_pass"])  # 93 score gate cancel nahi karta
    def test_friction_once_gross_net_separate_missing_none(self):
        row = audit([rec()], now=NOW)["records"][0]
        self.assertAlmostEqual(row["friction_total_r"], 0.101)
        self.assertAlmostEqual(row["counterfactual_net_r"], 0.899)
        row2 = audit([rec(spread_r=None)], now=NOW)["records"][0]
        self.assertIsNone(row2["friction_total_r"])
        self.assertIsNone(row2["counterfactual_net_r"])
    def test_future_incomplete_duplicate(self):
        out = audit([rec(), rec(),
                     rec(event_id="e2", signal_time="2027-01-01T00:00:00+05:00"),
                     rec(event_id="e3", candle_complete=False)], now=NOW)
        self.assertEqual(out["counted"], 1)
        self.assertEqual(out["acceptance"]["future_data_leakage"], 0)
        self.assertEqual(out["acceptance"]["duplicate_pnl"], 0)
    def test_horizons_delayed_open_aero(self):
        row = audit([rec(symbol="AEROUSDT", open_trade=True,
                         delayed_tag="delayed_signal",
                         horizons={"1h": 0.2})], now=NOW)["records"][0]
        self.assertEqual(row["horizons"], {"1h": 0.2, "4h": "PENDING",
                                           "24h": "PENDING"})
        self.assertEqual(row["evidence_bucket"], "delayed_signal")
        self.assertIsNone(row["counterfactual_net_r"])  # premature result nahi
        self.assertFalse(row["in_closed_stats"])
    def test_verdict_insufficient_when_incomplete_data(self):
        out = audit([rec(gate_config_version=None)], now=NOW)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertEqual(out["rule_change"], "NONE")

if __name__ == "__main__":
    unittest.main()
