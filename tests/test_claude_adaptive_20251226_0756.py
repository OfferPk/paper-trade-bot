"""Claude adaptive 2026-12-26 07:56 diagnostic tests.

Resolved record wapas tracking na ho, ghayb na ho; ginti ki
tareef status + seq_status dono. Qaida koi nahi badalta.
"""
import unittest

from paper_trade_bot.diagnostics import resolved_regression_check


class ResolvedRegressionCheckTest(unittest.TestCase):
    def test_seq_resolved_status_tracking_is_resolved(self):
        old = [{"signal_id": "A:1", "status": "tracking",
                "seq_status": "resolved"}]
        new = [{"signal_id": "A:1", "status": "tracking",
                "seq_status": "resolved"}]
        out = resolved_regression_check(old, new)
        self.assertEqual(out["old_resolved"], 1)
        self.assertTrue(out["ok"])

    def test_regressed_and_missing_flagged(self):
        old = [
            {"signal_id": "A:1", "status": "resolved"},
            {"signal_id": "B:2", "status": "tracking",
             "seq_status": "resolved"},
            {"signal_id": "C:3", "status": "tracking"},
        ]
        new = [{"signal_id": "A:1", "status": "tracking"}]
        out = resolved_regression_check(old, new)
        self.assertEqual(out["old_resolved"], 2)
        self.assertEqual(out["regressed_ids"], ["A:1"])
        self.assertEqual(out["missing_ids"], ["B:2"])
        self.assertFalse(out["ok"])

    def test_symbol_candle_identity_fallback(self):
        old = [{"symbol": "NEARUSDT", "candle_open_time_ms": 123,
                "status": "closed"}]
        new = [{"symbol": "NEARUSDT", "candle_open_time_ms": 123,
                "status": "closed"}]
        self.assertTrue(resolved_regression_check(old, new)["ok"])


if __name__ == "__main__":
    unittest.main()
