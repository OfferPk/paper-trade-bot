"""Claude Report #54: not_run label + seen candles save adapter."""
import tempfile, unittest
from paper_trade_bot.diagnostics import save_seen_candles, seen_sweep_status

class SeenSweepTest(unittest.TestCase):
    def test_not_run_vs_not_reproduced(self):
        self.assertEqual(seen_sweep_status(ran=False), "not_run")
        self.assertEqual(seen_sweep_status(ran=True, matched=False), "not_reproduced")
        self.assertEqual(seen_sweep_status(ran=True, matched=True), "reproduced")
    def test_save_and_no_refetch(self):
        calls = []
        def fetch(coin, start, end):
            calls.append(coin)
            return [{"ts": start + 900_000}, {"ts": start}]
        with tempfile.TemporaryDirectory() as d:
            r = save_seen_candles(["BTCUSDT"], fetch, d, start_ms=0, end_ms=2_700_000)
            self.assertEqual(r[0]["rows"], 2)
            self.assertEqual(r[0]["missing"], 1)
            self.assertEqual(len(r[0]["sha256"]), 64)
            save_seen_candles(["BTCUSDT"], fetch, d, start_ms=0, end_ms=2_700_000)
            self.assertEqual(calls, ["BTCUSDT"])
    def test_duplicate_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(AssertionError):
                save_seen_candles(["X"], lambda c, s, e: [{"ts": s}, {"ts": s}], d, start_ms=0, end_ms=2_700_000)

if __name__ == "__main__":
    unittest.main()
