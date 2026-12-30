import unittest
from paper_trade_bot.diagnostics import entry_record_audit


class EntryRecordAuditTest(unittest.TestCase):
    def test_eth_delayed_and_opened_before_price(self):
        # ETH 15m: candle 19:45 band, opened 19:56:58, price 19:57:07
        r = entry_record_audit(
            "2026-12-29T19:45:00+05:00",
            "2026-12-29T19:56:58.933829+05:00",
            "2026-12-29T19:57:07.936621+05:00",
            "2026-12-29T19:57:07.936621+05:00",
            0.5891)
        self.assertAlmostEqual(r["signal_age_seconds"], 727.936621, places=3)
        self.assertTrue(r["delayed"])
        self.assertEqual(r["evidence_bucket"], "delayed_signal")
        self.assertTrue(r["price_at_le_entry_at"])
        self.assertTrue(r["opened_before_price_at"])
        self.assertAlmostEqual(r["cost_to_risk"]["0.14"], 0.2376, places=3)
        self.assertAlmostEqual(r["cost_to_risk"]["0.3"], 0.5092, places=3)
        self.assertFalse(r["blocks_entry"])  # max-age gate QAIDA-TABDEELI

    def test_on_time_order_ok(self):
        r = entry_record_audit(
            "2026-12-29T20:00:00+05:00",
            "2026-12-29T20:00:30+05:00",
            "2026-12-29T20:00:25+05:00",
            "2026-12-29T20:00:30+05:00",
            1.0)
        self.assertFalse(r["delayed"])
        self.assertFalse(r["opened_before_price_at"])


if __name__ == "__main__":
    unittest.main()
