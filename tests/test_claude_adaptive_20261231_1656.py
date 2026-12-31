"""Claude Report #53: seen-year window freeze (estimated, QAIDON KE ANDAR)."""
import unittest
from paper_trade_bot.diagnostics import sweep_window_record

SEEN_START_MS = 1766880000000  # 2025-12-28 00:00 UTC
SEEN_END_MS = 1798416000000    # 2026-12-28 00:00 UTC, exclusive

class SeenWindowTest(unittest.TestCase):
    def test_seen_window_record(self):
        r = sweep_window_record("BTCUSDT", start_ms=SEEN_START_MS, end_ms=SEEN_END_MS)
        self.assertEqual(r["start_ms"], SEEN_START_MS)
        self.assertEqual(r["end_ms"], SEEN_END_MS)
        self.assertTrue(r["end_exclusive"])
        self.assertIn(str(SEEN_START_MS), r["cache_key"])
        self.assertIn(str(SEEN_END_MS), r["cache_key"])
    def test_seen_window_is_one_year(self):
        self.assertEqual(SEEN_END_MS - SEEN_START_MS, 365 * 24 * 3600 * 1000)

if __name__ == "__main__":
    unittest.main()
