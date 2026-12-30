import unittest
from paper_trade_bot.diagnostics import signal_age_record


class SignalAgeRecordTest(unittest.TestCase):
    def test_aero_delayed_signal(self):
        # AERO danger 60m: signal candle 15:00 PKT band, entry 15:57:44
        r = signal_age_record("2026-12-29T15:00:00+05:00",
                              "2026-12-29T15:57:44.787854+05:00")
        self.assertAlmostEqual(r["signal_age_seconds"], 3464.787854, places=3)
        self.assertFalse(r["on_time"])
        self.assertEqual(r["evidence_bucket"], "delayed_signal")
        self.assertFalse(r["blocks_entry"])  # max-age gate QAIDA-TABDEELI

    def test_on_time_within_120s(self):
        r = signal_age_record("2026-12-29T16:00:00+05:00",
                              "2026-12-29T16:01:00+05:00")
        self.assertEqual(r["signal_age_seconds"], 60.0)
        self.assertTrue(r["on_time"])
        self.assertEqual(r["evidence_bucket"], "on_time")

    def test_missing_signal_at(self):
        r = signal_age_record(None, "2026-12-29T16:01:00+05:00")
        self.assertIsNone(r["signal_age_seconds"])
        self.assertFalse(r["blocks_entry"])


if __name__ == "__main__":
    unittest.main()
