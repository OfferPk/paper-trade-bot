"""Claude Report #46: sweep unseen window/seed/cache-key freeze."""
import unittest

from paper_trade_bot.diagnostics import (
    SWEEP_UNSEEN_END_MS, SWEEP_UNSEEN_SEED, SWEEP_UNSEEN_START_MS,
    sweep_window_record)


class SweepWindowRecordTest(unittest.TestCase):
    def test_frozen_window_and_seed(self):
        r = sweep_window_record("BTCUSDT")
        self.assertEqual(r["start_ms"], 1733011200000)
        self.assertEqual(r["end_ms"], 1764547200000)
        self.assertTrue(r["end_exclusive"])
        self.assertEqual(r["seed"], 20261230)
        self.assertEqual(SWEEP_UNSEEN_START_MS, 1733011200000)
        self.assertEqual(SWEEP_UNSEEN_END_MS, 1764547200000)
        self.assertEqual(SWEEP_UNSEEN_SEED, 20261230)

    def test_cache_key_has_coin_route_start_end(self):
        r = sweep_window_record("ETHUSDT")
        self.assertEqual(
            r["cache_key"], "ETHUSDT_okx_1733011200000_1764547200000")
        # seen-year cache key is se alag hoga, takrao nahi
        seen = sweep_window_record(
            "ETHUSDT", start_ms=1764547200000, end_ms=1796083200000)
        self.assertNotEqual(r["cache_key"], seen["cache_key"])

    def test_route_okx_only_and_warmup_rules(self):
        with self.assertRaises(ValueError):
            sweep_window_record("BTCUSDT", route="binance")
        r = sweep_window_record("BTCUSDT")
        self.assertEqual(r["warmup"], "indicators_only")
        self.assertEqual(r["incomplete_trade"], "data_end")
        self.assertEqual(r["missing_coin"], "data_gap")
        self.assertEqual(r["rule_change"], "NONE")


if __name__ == "__main__":
    unittest.main()
