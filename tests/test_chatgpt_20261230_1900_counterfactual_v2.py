import unittest
from paper_trade_bot.diagnostics import (
    dry_run_pass_counterfactual_validation_v2 as audit)

NOW = "2026-12-30T19:10:00+05:00"
def rec(**kw):
    base = {"event_id": "e1", "signal_id": "s1", "symbol": "DOSUSDT",
            "signal_time": "2026-12-30T19:05:00+05:00",
            "candle_complete": True, "score": 82.60, "volume_ratio": 2.5,
            "gates": {"scout_volume": "PASS", "friction": "PASS"},
            "entry_fee_r": 0.031, "exit_fee_r": 0.031,
            "slippage_r": 0.031, "spread_r": 0.0,
            "live_ticker_ref": "mexc:DOSUSDT"}
    base.update(kw); return base

class TestCounterfactualV2(unittest.TestCase):
    def test_dos_dry_run_pass_unexecuted(self):
        row = audit([rec()], now=NOW)["records"][0]
        self.assertEqual(row["status"], "DRY_RUN_PASS_UNEXECUTED")
        self.assertEqual(row["execution"], "NONE")
        self.assertIsNone(row["ledger_pnl"])
    def test_no_fill_data_gap_no_pnl(self):
        for fs in ("NO_FILL", "DATA_GAP"):
            row = audit([rec(fill_status=fs, counterfactual_gross_r=1.0,
                             mfe_r=0.5, mae_r=-0.2)], now=NOW)["records"][0]
            self.assertIsNone(row["counterfactual_net_r"])
            self.assertIsNone(row["outcome"])
            self.assertIsNone(row["mfe_r"])
            self.assertIsNone(row["mae_r"])
    def test_partial_scan_not_complete(self):
        out = audit([rec()], scan_complete=False, now=NOW)
        self.assertFalse(out["scan_complete"])
        self.assertFalse(out["partial_scan_labeled_complete"])
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
    def test_horizon_status_separate(self):
        row = audit([rec(fill_status="VERIFIED_FILL",
                         counterfactual_gross_r=1.0,
                         horizons={"1h": 0.2})], now=NOW)["records"][0]
        self.assertEqual(row["horizon_status"],
                         {"1h": "RESOLVED", "4h": "PENDING",
                          "24h": "PENDING"})
        self.assertAlmostEqual(row["friction_total_r"], 0.093)
        self.assertAlmostEqual(row["counterfactual_net_r"], 0.907)
    def test_score_cannot_override_gate(self):
        row = audit([rec(symbol="WFIUSDT", score=87.72,
                         entry_fee_r=0.16, exit_fee_r=0.16,
                         slippage_r=0.158)], now=NOW)["records"][0]
        self.assertIn("friction", row["gate_fail"])
        self.assertEqual(row["status"], "REJECTED")
    def test_scout_volume_reject_algo_pendle(self):
        for sym, vol in (("ALGOUSDT", 1.30), ("PENDLEUSDT", 1.16)):
            row = audit([rec(symbol=sym, volume_ratio=vol,
                             gates={"friction": "PASS"})],
                        now=NOW)["records"][0]
            self.assertIn("scout_volume", row["gate_fail"])
    def test_future_incomplete_duplicate(self):
        out = audit([rec(), rec(),
                     rec(event_id="e2", signal_id="s2",
                         signal_time="2027-01-01T00:00:00+05:00"),
                     rec(event_id="e3", signal_id="s3",
                         candle_complete=False)], now=NOW)
        self.assertEqual(out["counted"], 1)
        self.assertEqual(out["duplicate_pnl"], 0)
        self.assertEqual(out["future_leakage"], 0)
    def test_rule_change_none(self):
        out = audit([rec()], now=NOW)
        self.assertEqual(out["rule_change"], "NONE")
        self.assertEqual(out["version"], "v2")

if __name__ == "__main__":
    unittest.main()
