"""Claude Report #47: AERO danger exit audit diagnostic."""
import unittest

from paper_trade_bot.diagnostics import danger_exit_audit_record

AERO = {
    "symbol": "AEROUSDT", "direction": "long", "timeframe_minutes": 60,
    "entry": 0.3794, "stop": 0.37220072173702323,
    "target": 0.39739819565744194, "margin": 20.0, "leverage": 5.0,
    "pnl": 4.576311, "costs": 0.167547,
    "exit_bar_interval_minutes": 30,
    "evidence_bucket": "delayed_signal",
}


class DangerExitAuditTest(unittest.TestCase):
    def test_net_r_and_cost(self):
        r = danger_exit_audit_record(AERO)
        self.assertAlmostEqual(r["net_r"], 2.4117, places=3)
        self.assertAlmostEqual(r["cost_to_risk"], 0.0883, places=3)
        self.assertTrue(r["delayed"])
        self.assertTrue(r["data_gap"])

    def test_interval_mismatch_flagged(self):
        self.assertTrue(danger_exit_audit_record(AERO)["interval_mismatch"])
        same = {**AERO, "exit_bar_interval_minutes": 60}
        self.assertFalse(danger_exit_audit_record(same)["interval_mismatch"])

    def test_stop_before_target_on_1m(self):
        candles = [{"high": 0.380, "low": 0.376},
                   {"high": 0.399, "low": 0.396}]
        r = danger_exit_audit_record(AERO, candles)
        self.assertFalse(r["stop_before_target"])
        self.assertEqual(r["candles_1m_checked"], 2)
        hit = [{"high": 0.380, "low": 0.370},
               {"high": 0.399, "low": 0.396}]
        self.assertTrue(
            danger_exit_audit_record(AERO, hit)["stop_before_target"])


if __name__ == "__main__":
    unittest.main()
