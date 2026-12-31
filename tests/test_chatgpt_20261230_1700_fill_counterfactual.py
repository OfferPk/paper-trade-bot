import unittest
from paper_trade_bot.diagnostics import (
    dry_run_pass_fill_and_rejection_counterfactual_v1 as audit)

NOW = "2026-12-30T17:10:00+05:00"
def rec(**kw):
    base = {"event_id": "e1", "signal_id": "s1", "symbol": "NEARUSDT",
            "signal_time": "2026-12-30T17:01:00+05:00",
            "candle_complete": True, "score": 89.40, "volume_ratio": 2.462,
            "gates": {"scout_volume": "PASS", "friction": "PASS"},
            "entry_fee_r": 0.035, "exit_fee_r": 0.036,
            "slippage_r": 0.035, "spread_r": 0.0,
            "live_ticker_ref": "mexc:NEARUSDT"}
    base.update(kw); return base

class TestFillCounterfactual(unittest.TestCase):
    def test_no_fill_pnl_none_not_zero_no_outcome(self):
        row = audit([rec(fill_status="NO_FILL",
                         counterfactual_gross_r=1.0, mfe_r=0.5)],
                    now=NOW)["records"][0]
        self.assertIsNone(row["counterfactual_net_r"])
        self.assertIsNone(row["outcome"])
        self.assertIsNone(row["mfe_r"])  # fill se pehle MFE/MAE nahi
        self.assertEqual(row["execution"], "NONE")
    def test_data_gap_not_win_loss(self):
        row = audit([rec(fill_status="DATA_GAP",
                         counterfactual_gross_r=-1.0)], now=NOW)["records"][0]
        self.assertIsNone(row["outcome"])
        self.assertIsNone(row["counterfactual_net_r"])
    def test_verified_fill_costs_once_horizons_separate(self):
        row = audit([rec(fill_status="VERIFIED_FILL",
                         counterfactual_gross_r=1.0,
                         horizons={"1h": 0.2})], now=NOW)["records"][0]
        self.assertAlmostEqual(row["friction_total_r"], 0.106)
        self.assertAlmostEqual(row["counterfactual_net_r"], 0.894)
        self.assertEqual(row["horizons"],
                         {"1h": 0.2, "4h": "PENDING", "24h": "PENDING"})
    def test_missing_cost_component_total_none(self):
        row = audit([rec(fill_status="VERIFIED_FILL", spread_r=None,
                         counterfactual_gross_r=1.0)], now=NOW)["records"][0]
        self.assertIsNone(row["friction_total_r"])
        self.assertIsNone(row["counterfactual_net_r"])
    def test_near_boundary_volume_not_pass(self):
        row = audit([rec(symbol="DOSUSDT", volume_ratio=1.960,
                         gates={"friction": "PASS"})], now=NOW)["records"][0]
        self.assertIn("scout_volume", row["gate_fail"])
        self.assertEqual(row["status"], "REJECTED")
    def test_high_friction_reject_wfi(self):
        row = audit([rec(symbol="WFIUSDT", score=94.0, volume_ratio=2.144,
                         entry_fee_r=0.16, exit_fee_r=0.16,
                         slippage_r=0.166, spread_r=0.0,
                         gates={"scout_volume": "PASS"})],
                    now=NOW)["records"][0]
        self.assertIn("friction", row["gate_fail"])  # 94 score gate cancel nahi
    def test_future_incomplete_duplicate_one_event(self):
        out = audit([rec(), rec(),
                     rec(event_id="e2", signal_id="s2",
                         signal_time="2027-01-01T00:00:00+05:00"),
                     rec(event_id="e3", signal_id="s3",
                         candle_complete=False)], now=NOW)
        self.assertEqual(out["counted"], 1)
        self.assertEqual(out["duplicate_pnl"], 0)
        self.assertEqual(out["future_leakage"], 0)
    def test_verdict_insufficient_when_incomplete(self):
        out = audit([rec(signal_id=None)], now=NOW)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertEqual(out["rule_change"], "NONE")

if __name__ == "__main__":
    unittest.main()
