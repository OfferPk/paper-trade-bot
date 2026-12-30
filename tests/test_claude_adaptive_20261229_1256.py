import unittest
from paper_trade_bot.diagnostics import live_entry_record


class Claude1256LiveEntry(unittest.TestCase):
    def test_fresh_ticker_record_complete(self):
        r = live_entry_record(
            signal_at="2026-12-29T13:00:00+05:00",
            price_at="2026-12-29T13:00:05+05:00",
            entry_at="2026-12-29T13:00:08+05:00",
            signal_close=100.0, live_price=101.0, fill=101.05,
            stop_dist=2.0)
        self.assertEqual(r["entry_model"], "live_v1")
        self.assertTrue(r["ticker_fresh"])
        self.assertTrue(r["entry_allowed"])
        self.assertEqual(r["drift_R"], 0.5)
        self.assertEqual(r["slippage"], 0.05)
        self.assertFalse(r["fallback_to_candle_close"])
        self.assertFalse(r["blocks_entry_on_drift"])

    def test_stale_ticker_blocks_no_fallback(self):
        r = live_entry_record(
            signal_at="2026-12-29T13:00:00+05:00",
            price_at="2026-12-29T13:00:00+05:00",
            entry_at="2026-12-29T13:00:30+05:00",
            signal_close=100.0, live_price=101.0, fill=None,
            stop_dist=2.0)
        self.assertFalse(r["ticker_fresh"])
        self.assertFalse(r["entry_allowed"])
        self.assertFalse(r["fallback_to_candle_close"])

    def test_missing_live_price_no_entry(self):
        r = live_entry_record(
            signal_at="2026-12-29T13:00:00+05:00", price_at=None,
            entry_at="2026-12-29T13:00:08+05:00",
            signal_close=100.0, live_price=None, fill=None,
            stop_dist=2.0)
        self.assertFalse(r["entry_allowed"])
        self.assertIsNone(r["drift_R"])

    def test_big_drift_logged_not_blocked(self):
        r = live_entry_record(
            signal_at="2026-12-29T13:00:00+05:00",
            price_at="2026-12-29T13:00:05+05:00",
            entry_at="2026-12-29T13:00:06+05:00",
            signal_close=100.0, live_price=110.0, fill=110.0,
            stop_dist=2.0)
        self.assertEqual(r["drift_R"], 5.0)
        self.assertTrue(r["entry_allowed"])
        self.assertFalse(r["blocks_entry_on_drift"])


if __name__ == "__main__":
    unittest.main()
