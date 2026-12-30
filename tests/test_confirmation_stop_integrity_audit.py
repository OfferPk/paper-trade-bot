import unittest
from paper_trade_bot.diagnostics import (
    confirmation_and_stop_distance_integrity_audit_v1 as audit)

NOW = "2026-12-30T11:00:00+05:00"
def rec(**kw):
    base = {"event_id": "e1", "symbol": "BTCUSDT",
            "signal_time": "2026-12-30T10:57:00+05:00",
            "candle_complete": True, "score": 81.8,
            "macro_status": "FAIL", "scout_volume_status": "FAIL",
            "entry": 100.0, "stop": 97.0, "stop_distance_pct": 3.0,
            "stop_config_version": "v1",
            "confirmations": [{"status": "PASS", "source": "scan",
                               "timestamp": "2026-12-30T10:57:00+05:00"}]}
    base.update(kw); return base

class TestAudit(unittest.TestCase):
    def test_missing_never_pass_and_score_no_override(self):
        out = audit([rec()], now=NOW)
        row = out["records"][0]
        self.assertEqual(row["confirmation_labels"], ["PASS", "MISSING", "MISSING"])
        self.assertFalse(row["eligible"])  # 81.8 score macro/scout cancel nahi karta
    def test_stale_not_valid(self):
        out = audit([rec(confirmations=[{"status": "PASS", "source": "s",
                    "timestamp": "2026-12-20T10:00:00+05:00"}])], now=NOW)
        self.assertEqual(out["records"][0]["confirmation_labels"][0], "STALE")
    def test_stop_reproducible(self):
        self.assertTrue(audit([rec()], now=NOW)["records"][0]["stop_distance_reconciled"])
        self.assertFalse(audit([rec(stop_distance_pct=9.9)], now=NOW)
                         ["records"][0]["stop_distance_reconciled"])
    def test_future_and_incomplete_rejected_duplicate_once(self):
        out = audit([rec(), rec(), rec(event_id="e2", signal_time="2027-01-01T00:00:00+05:00"),
                     rec(event_id="e3", candle_complete=False)], now=NOW)
        self.assertEqual(out["counted"], 1)
        self.assertEqual(out["acceptance"]["future_data_leakage"], 0)
        self.assertEqual(out["acceptance"]["duplicate_pnl"], 0)
    def test_open_aero_delayed_tag_outside_closed(self):
        out = audit([rec(symbol="AEROUSDT", open_trade=True,
                         delayed_tag="delayed_signal")], now=NOW)
        row = out["records"][0]
        self.assertTrue(row["open_trade"]); self.assertFalse(row["in_closed_stats"])
        self.assertEqual(row["delayed_tag"], "delayed_signal")
        self.assertIsNone(row["paper_pnl"])

if __name__ == "__main__":
    unittest.main()
