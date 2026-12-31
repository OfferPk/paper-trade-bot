"""Claude Report #48 diagnostic: sweep fetch window qaiday ke andar.

fetch_okx_15m mein end_ms pehle se hai; ye test sabit karta hai ke
window se bahar ki candle, duplicate aur adhoori (confirm=0) candle
andar nahi aati, aur cache key mein coin/route/start/end hain.
Entry qaida nahi badla.
"""
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from paper_trade_bot.diagnostics import sweep_window_record
from paper_trade_bot.reset import fetch_okx_15m

MIN15 = 15 * 60 * 1000
END = 1764547200000  # 2025-12-01 UTC exclusive (preregistration)


def _row(ts, confirm="1"):
    return [str(ts), "100", "101", "99", "100.5", "10", "0", "0", confirm]


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class SweepWindowTest(unittest.TestCase):
    def test_end_ms_window_excludes_outside_duplicate_unconfirmed(self):
        rows = [
            _row(END - MIN15),          # aakhri mukammal, andar
            _row(END - MIN15),          # duplicate
            _row(END),                  # end ke baad band, bahar
            _row(END - 2 * MIN15, "0"),  # adhoori, bahar
            _row(END - 3 * MIN15),      # andar
        ]
        payload = json.dumps({"data": rows}).encode()
        calls = []

        def opener(req, timeout=30):
            calls.append(req.full_url)
            # pehli call data, doosri khaali taake loop rukay
            return _Resp(payload if len(calls) == 1 else b'{"data": []}')

        candles = fetch_okx_15m("BTCUSDT", days=1, opener=opener, end_ms=END)
        times = [c["open_time_ms"] for c in candles]
        self.assertEqual(times, [END - 3 * MIN15, END - MIN15])
        self.assertTrue(all(t + MIN15 <= END for t in times))

    def test_cache_key_has_coin_route_start_end(self):
        rec = sweep_window_record("BTCUSDT")
        self.assertIn("BTCUSDT", rec["cache_key"])
        self.assertIn("okx", rec["cache_key"])
        self.assertIn(str(rec["start_ms"]), rec["cache_key"])
        self.assertIn(str(rec["end_ms"]), rec["cache_key"])
        self.assertTrue(rec["end_exclusive"])

    def test_seen_aggregate_row(self):
        path = (Path(__file__).resolve().parents[1]
                / "data" / "danger_skills_backtest.json")
        data = json.loads(path.read_text())
        full = (data["skills"]["liquidity_sweep_divergence"]
                ["per_timeframe"]["60m"]["full"])
        self.assertEqual(
            (full["closed"], full["win"], full["lose"], full["net_pnl"]),
            (296, 106, 190, 50.646))


if __name__ == "__main__":
    unittest.main()
